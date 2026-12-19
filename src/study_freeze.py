"""Verify the committed Colab timing data and seal the pre-test design."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import config as C
from agent import digest, save_text
import retry_engine as engine
import retry_report as report
import study_analysis as analysis
import study_design as design


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path):
    return path.relative_to(C.REPO_DIR).as_posix()


def checked_hashes():
    p = C.P4_PILOT
    assert sha(p/"checksums.json") == C.P4_CHECKSUM, "Wrong pilot checksum list"
    hashes = json.loads((p/"checksums.json").read_text())
    for name, expected in hashes.items():
        assert Path(name).name == name and sha(p/name) == expected, name
    for file, expected in C.P4_REFERENCES.items():
        assert sha(file) == expected, file
    d = json.loads((p/"decision.json").read_text())
    plan = json.loads((p/"manifest.json").read_text())
    assert d["namespace"] == C.NS_TIMING_RETRY == plan["namespace"]
    assert d["prior"] == C.P4_PREVIOUS_ID
    assert d["version"] == C.P4_PILOT_ID == digest([d[k] for k in
        ("contract","measurements","analysis","regression_digest")])
    assert d["status"] == "PROVISIONAL" and d["flags"] == []
    assert d["analysis"] == sha(C.SRC/"retry_report.py")
    assert d["contract"] == digest(plan)
    assert d["bootstrap_seed"] == C.P3_SEED and d["draws"] == C.P3_DRAWS
    # The extended file is locked separately. The pilot predates this suffix.
    now = engine.contract()
    now["modules"]["config"] = hashlib.sha256((C.SRC/"config.py").read_bytes()[:C.P4_CONFIG_BYTES]).hexdigest()
    assert digest(now) == d["contract"], "A measured module or pilot design changed"
    key = digest([plan,d["prior"],d["platform"],sha(C.SRC/"retry_regression.py")])
    assert digest((p/"regression.csv").read_text()) == d["regression_digest"]
    reg = pd.read_csv(p/"regression.csv")
    assert reg.uid.tolist() == [f"{i:02d}_{s}_{m}_0" for i,s,m in C.P3B_REGRESSION]
    assert reg.key.eq(key).all() and reg.prior.eq(d["prior"]).all()
    assert reg[["checked","proved","same_input"]].eq(True).all().all()
    assert reg.cost100.eq(reg.reference_cost100).all() and reg.flights.eq(reg.reference_flights).all()
    return plan,d


def traces(plan,d):
    p = C.P4_PILOT
    heads = json.loads((p/"inputs.json").read_text())
    assert len(heads) == len(plan["farms"]) == C.P3_PER * len(C.P4_STRATA)
    tasks = [t for entry in plan["farms"] for t in entry["runs"]]
    rows = [json.loads(line) for line in (p/"traces.jsonl").read_text().splitlines()]
    assert len(tasks) == len(rows) == d["attempts"] == len({t["uid"] for t in tasks})
    assert d["measurements"] == digest([r["output_hash"] for r in rows])
    assert sum(bool(r["timeout"]) for r in rows) == d["timeouts"]
    assert sum(not r["start_failed"] for r in rows) == d["started"]
    groups = {}
    for t,r in zip(tasks,rows):
        assert all(r[k] == v for k,v in t.items()), t["uid"]
        assert digest({k:v for k,v in r.items() if k!="output_hash"}) == r["output_hash"]
        h = heads[r["farm"]]
        assert h["spec"] == plan["farms"][r["farm"]]["spec"]
        assert h["runtime"] == d["platform"] and h["host"] == r["host"]
        assert r["contract"] == d["contract"] and r["input"] == h["input"]
        assert r["start_failed"] == bool(h["missing"])
        times = [t["t"] for t in r["trace"]]
        assert times == sorted(times) and all(0<=s<=r["elapsed"]<=C.P3_LIMIT for s in times)
        groups.setdefault((r["farm"],r["source"]),[]).append(r)
    for group in groups.values():
        engine.check_group(group)
    return rows


def check_table(actual, name, fields):
    saved = pd.read_csv(C.P4_PILOT/name)
    assert len(saved) == len(actual)
    for key in fields:
        a,b = actual[key],saved[key]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            np.testing.assert_allclose(a.to_numpy(float),b.to_numpy(float),
                rtol=C.P4_ROUND_TOL,atol=C.P4_ROUND_TOL,equal_nan=True,err_msg=name+" "+key)
        else:
            assert a.astype("string").fillna("").tolist() == b.astype("string").fillna("").tolist(), (name,key)


def replay():
    plan,d = checked_hashes()
    rows = traces(plan,d)
    frame = pd.DataFrame([report.at(r,t) for t in C.P3_DEADLINES for r in rows])
    gates,deadline = report.deadlines(frame)
    assert d["deadline"] == deadline == C.P4_SECONDS
    check_table(gates,"deadlines.csv",gates.columns)
    selected = frame[frame.deadline.eq(deadline)].copy()
    check_table(selected,"selected.csv",["uid","status","solved","proved","censored",
                                        "flights","cost100","first_s","proof_s","capped_s"])
    full = frame[frame.deadline.eq(C.P3_LIMIT)]
    totals = report.contrasts(report.paired(full))
    check_table(totals,"ceiling_contrasts.csv",totals.columns)
    for method in ("binary","scan"):
        comp = totals[totals.rival.eq(method)]
        assert comp.both_proved.sum() == comp.events.sum()
    primary = selected[selected.repeat.eq(0)].copy()
    # The timing pilot did not store a coverage flag. The formula here uses
    # all matched cases, so it requires no assumption about initial coverage.
    stats,n = report.precision(report.paired(selected))
    check_table(stats,"precision.csv",stats.columns)
    assert n == d["precision_size"] == C.P4_N
    cross = analysis.bootstrap(analysis.endpoints(analysis.comparisons(
        primary.assign(affected=pd.NA)))).set_index("metric").loc[stats.metric]
    for col in ("numerator","denominator","estimate","bootstrap_sd","undefined"):
        np.testing.assert_allclose(cross[col],stats[col],atol=C.P4_ROUND_TOL,rtol=C.P4_ROUND_TOL)
    per = primary[~primary.start_failed].groupby(["cause","method"]).capped_s.mean()
    hours = n * sum(len(s)*per.loc[k].sum() for k,s in
                    [("service",C.SERVICES),("camera",C.CAMERAS)])/3600
    assert np.isclose(hours,d["estimated_compute_hours"],rtol=C.P4_ROUND_TOL,atol=C.P4_ROUND_TOL)
    return d,gates,stats


def protocol(d,stamp,order_text):
    return f"""# REFLY | Confirmation protocol

Recorded {stamp}. Pilot commit `{C.P4_PILOT_COMMIT}`. The original timing pilot remains on HOLD. The [second pilot](../reports/03b_timing/{d['version']}/decision.md) sets the resource limits. Neither pilot, the six earlier checks nor the eight development farms enter confirmation.

## Question and population

After a processing service loses trust, how much do retained images reduce the number and price of new flights and processing jobs needed to restore valid panel coverage? Every scene and price is synthetic. The endpoint is a verified plan under successful execution. A separate experiment studies execution failures.

Use {C.P4_N} new farms with {C.P4_PER} per stratum. Cross 64 or 128 panels with retention 0.25 or 0.75 and balanced or concentrated service assignment. Keep the original 2 × 4 block and band catalogue, 20-unit dispatch fee, processing fees of 1, 2 and 4, inclusive angle limits of 20 and 75 degrees and the independent corner check. Require two different cameras on two distinct raw images per panel. Retain all nominal raw frames until the recovery decision. Preserve already valid products.

Each farm contributes all three service withdrawals and all four camera withdrawals. Reset the same nominal paid mission for each event. The primary population has {C.P4_N*len(C.SERVICES)} scheduled service events. The {C.P4_N*len(C.CAMERAS)} camera events are secondary. Keep failed starts, ties, already valid cases, refusals and timeouts. Never replace a farm. Record coverage loss before repair with the surviving paid jobs and the actual withdrawn source. Report the coverage-losing subset as a descriptive comparison.

## Methods, order and timing

The order file contains identifiers and method positions only. A separate notebook will derive each farm stream with seed_of(namespace, stratum, replicate, stream). Use `{C.NS_TEST_V3}` for confirmation. Draw the base order once with the order key. Its stored value is {order_text}. Rotate left by the farm number plus the source index, modulo seven. Use zero-based sources in this order — {", ".join(C.P4_SOURCES)}. This avoids assigning the same first method to one source across every farm. No timing repeats enter the main study.

- a permits eligible historic and nominal processing. b blocks historic replay. c permits new processing only on newly flown frames. Each uses the same exact flight test and reduced pricing search. Minimise new flights first, then total incremental cost in integer hundredths. Allow zero, one or two new one-use trips.
- d is the main trip-aware greedy rival with replay. Multi uses three first choices. The binary model reconstructs raw pairs independently. The row scan independently enumerates routes and shares pricing with a. Both references have the same action set as a.
- Use one isolated, single-threaded CPU worker at a time. Give every method {C.P4_SECONDS} seconds from loss-specific filtering through independent validation. Exclude worker setup, common scene preparation and storage. Preserve the pilot solver settings, including its internal 30-second limit and zero relative gap. Enforce the shorter external limit. Count a proposal only when verified within the window. Save the job IDs, loss mask, blocked jobs, minimum-flight evidence, price bounds, gap, proof, timings and outcome. Record the input digest and runtime. Reuse only matching checked records. Preserve conflicting records for diagnosis.
- A timeout with a valid plan remains a verified plan with an open price unless a proof arrived. A timeout without a plan is unresolved. A negative result requires a checked obstruction. Keep structural impossibility separate from exceeding two flights. Any independent disagreement or invalid proof stops the affected claim. Never credit a later solver return to an earlier deadline.

## Locked analysis

The entry point is `study_analysis.analyse(records, order)`. Require one row per scheduled call and the saved order. Report jointly verified, a-only, comparator-only and neither counts plus failure modes on the full scheduled population. A failed start contributes neither. Count extra verified repairs per 100 as 100 times the difference of exclusive counts divided by scheduled events.

Primary savings are the mean of c minus a for flights and for the whole incremental price among jointly verified service plans. Include zero differences and adverse outcomes. A failure has no flight or cost value. Distinguish verified incumbent effects from the joint cost-proof subset. Report bounds and the number left open. An optimality statement applies only where both proofs closed. The a versus c effect reflects legal access to replay.

For d and multi, use cases where a supplied a verified plan. Show longer plans, explicit greedy refusals and deadlines without a plan separately. Report matched and equal-flight cost differences. Describe a versus b and b versus c through the number of budgets supported by the returned plan. Count three minus its flight count on a verified plan and zero otherwise solely for this budget measure. This decomposition uses all events. Show time to verification, time to proof and unresolved counts for the references separately.

Resample whole farms within each of eight strata with {C.P3_DRAWS:,} draws and seed {C.P3_SEED}. Carry every policy and withdrawal together. Recompute ratios of totals in every draw. Use equal weights across strata and linear percentiles at 2.5% and 97.5%. Report undefined draws and exclude them only from the percentile calculation. With a zero denominator or more than 1% undefined draws for either primary endpoint, withhold the joint claim. Require both one-sided 97.5% lower bounds strictly above zero for joint savings. Zero is a directional threshold. No minimum useful operational benefit is assumed. The pilot precision targets are design inputs. Payment and flight comparisons are exact integers. Solver integrality tolerance is {C.P3_TOL:g}. CSV replay uses {C.P4_ROUND_TOL:g} relative and absolute tolerance.

## Separation and release

The measured planning estimate is {d['estimated_compute_hours']*60:.1f} minutes of timed work plus setup, checkpoints and analysis. Publish signed farm results, per-source and stratum summaries, uncertainty, ties, unresolved cases and adverse examples. Repeat-route c, uncapped dispatch and lower dispatch fees are separate sensitivity analyses. Keep the {C.P4_STRESS_N} execution stress farms in `{C.NS_STRESS_V3}`, six per stratum with three paired outcome streams per service. The initial simulation probabilities are 0.85 for a flight and 0.90 for processing. Never pool these with the primary data.

The [machine record](../reports/04_freeze/freeze.json) binds this protocol, the tested code and the [order](../reports/04_freeze/order.csv). After the freeze commit, the next notebook must verify those hashes before generating any test farm. A changed scientific choice requires an explicit amendment before use. If viewed results influenced that change, use fresh data.
"""


def save_locked(path,body):
    if path.exists():
        assert path.read_bytes() == body.encode(), f"Existing freeze differs at {path.name}"
    else:
        save_text(path,body)


def verify():
    lock = json.loads(C.P4_LOCK.read_text())
    assert lock["id"] == digest(lock["record"])
    record = lock["record"]
    assert record["pilot"] == C.P4_PILOT_ID
    assert (record["farms"],record["deadline_s"]) == (C.P4_N,C.P4_SECONDS)
    for filename,h in record["hashes"].items():
        assert sha(C.REPO_DIR/filename) == h, filename
    assert record["order"] == list(design.base_order())
    assert C.P4_ORDER.read_text() == design.schedule().to_csv(index=False,lineterminator="\n")
    assert C.DESIGN_LOG.read_text().count("<!-- freeze-"+lock["id"]+" -->") == 1
    return lock


def seal(d,gates,stats):
    assert d["version"] == C.P4_PILOT_ID and d["status"] == "PROVISIONAL" and not d["flags"]
    assert d["deadline"] == C.P4_SECONDS and d["precision_size"] == C.P4_N
    if C.P4_LOCK.exists():
        stamp = json.loads(C.P4_LOCK.read_text())["record"]["utc"]
    elif C.P4_PROTOCOL.exists():
        stamp = C.P4_PROTOCOL.read_text().split("Recorded ",1)[1].split(". Pilot commit",1)[0]
    else:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    schedule = design.schedule()
    save_locked(C.P4_ORDER,schedule.to_csv(index=False,lineterminator="\n"))
    save_locked(C.P4_PROTOCOL,protocol(d,stamp,", ".join(design.base_order())))
    # Preserve the exact checked files rather than serialising floats a second time.
    save_locked(C.P4_GATES,(C.P4_PILOT/"deadlines.csv").read_text())
    save_locked(C.P4_PRECISION,(C.P4_PILOT/"precision.csv").read_text())
    paths = [C.SRC/(m+".py") for m in C.P4_MODULES]
    paths += [C.TESTS/C.P4_TEST,C.P4_ORDER,C.P4_PROTOCOL,C.P4_GATES,C.P4_PRECISION,
              C.P4_PILOT/"checksums.json",C.P4_PILOT/"decision.json",*C.P4_REFERENCES]
    record = dict(utc=stamp, pilot_commit=C.P4_PILOT_COMMIT, pilot=d["version"],
        previous=d["prior"], pilot_contract=d["contract"], pilot_platform=d["platform"],
        status="DESIGN_FROZEN", farms=C.P4_N, per_stratum=C.P4_PER, strata=C.P4_STRATA,
        sources=C.P4_SOURCES, methods=C.P4_METHODS, order=design.base_order(),
        rotation="(farm + source_index) % 7", calls=len(schedule),
        service_events=C.P4_N*len(C.SERVICES), camera_events=C.P4_N*len(C.CAMERAS),
        deadline_s=d["deadline"], threads=1, max_new_flights=C.MAX_NEW_FLIGHTS,
        test=C.NS_TEST_V3, stress=C.NS_STRESS_V3, streams=C.P3_STREAMS,
        excluded_namespaces=[C.NS_DEV,C.NS_TIMING_V3,C.NS_TIMING_RETRY,C.P3_WARM],
        stress_farms=C.P4_STRESS_N, bootstrap_draws=C.P3_DRAWS, bootstrap_seed=C.P3_SEED,
        alpha=C.P4_ALPHA, lower_threshold=C.P4_NULL, max_undefined=C.P3_UNDEFINED,
        primary_effects=["flights","cost"], comparator="c", greedy="d", replay_limit_s=C.P3_LIMIT,
        prior_timed_hours=d["estimated_compute_hours"], analysis="study_analysis.analyse",
        hashes={rel(path):sha(path) for path in paths})
    key = digest(record)
    body = json.dumps(dict(id=key,record=record),indent=2,sort_keys=True,allow_nan=False)+"\n"
    save_locked(C.P4_LOCK,body)
    marker = "<!-- freeze-"+key+" -->"
    log = C.DESIGN_LOG.read_text()
    if marker not in log:
        note = f"""## Confirmation design · {stamp}

{marker}

The Colab retry at `{C.P4_PILOT_COMMIT[:7]}` passed the earlier proof rules. The original HOLD remains in the record. The three gated methods each proved 96 of 96 service decisions at two seconds. The binary model proved 71 at that deadline. All 128 events agreed with both references by 30 seconds. These are pilot results.

Freeze {C.P4_N} new farms, {C.P4_SECONDS} seconds per method, {len(schedule):,} calls and the paired farm analysis. Rotate the seven methods across both farm and source. Keep confirmation in `{C.NS_TEST_V3}` and stress in `{C.NS_STRESS_V3}`. No held-out outcomes were used here.

[Protocol and exclusions](freeze_04.md) · [Order and source hashes](../reports/04_freeze/freeze.json) · [Analysis](../src/study_analysis.py)

Freeze ID `{key}`
"""
        save_text(C.DESIGN_LOG,log.rstrip()+"\n\n"+note)
    return verify()
