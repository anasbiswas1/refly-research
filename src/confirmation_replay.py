"""Rebuild confirmation tables from the original traces without rerunning the timed study."""
from pathlib import Path
import json
from io import StringIO
import numpy as np
import pandas as pd
import config as C
import confirmation_engine as engine
import confirmation_report as report
from agent import digest, save_text
from study_freeze import sha


def read_confirmation(lock_id, result_id):
    manifest, order = engine.contract(lock_id)
    index = engine.validate_publication(manifest)
    assert index["id"] == result_id
    p = C.P5_REPORTS
    summary = json.loads((p/"results.json").read_text())
    assert summary["contract"] == manifest["key"] and summary["freeze"] == lock_id
    headers = json.loads((p/"inputs.json").read_text())
    rows = [json.loads(r) for r in (p/"traces.jsonl").read_text().splitlines()]
    assert [h["spec"]["farm"] for h in headers] == list(range(C.P4_N))
    assert [r["uid"] for r in rows] == order.uid.tolist()
    assert len(rows) == summary["calls"] and sum(r["timeout"] for r in rows) == summary["timeouts"]
    records = pd.DataFrame([engine.snapshot(r,headers[r["farm"]]) for r in rows])
    tables, claims, body = report.summarize(records, order)
    assert claims == summary["claims"]
    assert (p/"summary.md").read_text().startswith(body)
    assert np.isclose(records.capped_s.sum(),summary["charged_worker_seconds"],
                      rtol=C.P4_ROUND_TOL,atol=C.P4_ROUND_TOL)
    # Compare CSV representations so a blank field is parsed identically on both sides.
    for name, frame in dict(records=records,**tables).items():
        original = pd.read_csv(p/(name+".csv"))
        rebuilt = pd.read_csv(StringIO(frame.to_csv(index=False)))
        pd.testing.assert_frame_equal(original,rebuilt,check_dtype=False,check_exact=False,
                                      rtol=C.P4_ROUND_TOL,atol=C.P4_ROUND_TOL)
    print(f"Verified {len(index['files'])} released files. Rebuilt {1+len(tables)} tables.")
    print(f"Replayed {len(rows):,} records. All frozen estimates and decision flags agree.")
    return manifest, headers, rows, records, tables, summary


def matched_costs(records, jobs):
    expected = records.loc[records.solved, ["uid","flights","cost100"]].reset_index(drop=True)
    pd.testing.assert_frame_equal(expected, jobs[expected.columns].reset_index(drop=True), check_dtype=False)
    assert jobs.uid.is_unique and (jobs.flight100+jobs.processing100==jobs.cost100).all()
    keys = ["farm","source"]
    x = records.merge(jobs.drop(columns=keys+["method","cost100","flights"]),
                      on="uid",how="left",validate="one_to_one")
    measures = ["flights","flight100","processing100","cost100"]
    result, examples, budget, matrix = [], [], [], []
    for cause,group in x.groupby("cause"):
        policies = {k:v.set_index(keys).sort_index() for k,v in group.groupby("method")}
        a = policies["a"]
        for right in ("b","c","d","multi","binary","scan"):
            y = policies[right]
            assert a.index.equals(y.index)
            for (lf,rf),n in pd.DataFrame({
                "a":a.flights.fillna(-1).astype(int),
                "r":y.flights.fillna(-1).astype(int)}).groupby(["a","r"]).size().items():
                matrix.append(dict(cause=cause,right=right,
                    refly=str(lf) if lf>=0 else "no plan",
                    rival=str(rf) if rf>=0 else "no plan",events=int(n)))
            both = a.solved & y.solved
            for cohort,sub in (("all matches",both),("coverage lost",both & a.affected.eq(True)),
                               ("equal flights",both & a.flights.eq(y.flights))):
                rec = dict(cause=cause,right=right,cohort=cohort,matched=int(sub.sum()),
                           farms=int(a.loc[sub].index.get_level_values("farm").nunique()),
                           proved=int((sub & a.proved & y.proved).sum()))
                for field in measures:
                    saved = y.loc[sub,field]-a.loc[sub,field]
                    rec.update({f"a_{field}":int(a.loc[sub,field].sum()) if sub.any() else None,
                                f"rival_{field}":int(y.loc[sub,field].sum()) if sub.any() else None,
                                f"saved_{field}":int(saved.sum()) if sub.any() else None})
                result.append(rec)
        for cap in range(C.MAX_NEW_FLIGHTS+1):
            within = {k:int(policies[k].flights.le(cap).sum()) for k in ("a","b","c")}
            assert within["c"]<=within["b"]<=within["a"]
            budget.append(dict(cause=cause,max_flights=cap,scheduled=len(a),**within,
                               nominal_gain=within["b"]-within["c"],
                               historic_gain=within["a"]-within["b"]))
        if cause == "service":
            c,d,m = [policies[k] for k in ("c","d","multi")]
            # Each example is the first eligible event in farm and source order.
            groups = {
                "replay replaces two flights":a.flights.eq(0) & c.flights.eq(2),
                "extra recovery":a.solved & ~c.solved,
                "greedy sends an extra trip":d.flights.gt(a.flights),
                "greedy misses a feasible case":a.solved & d.status.eq("greedy refusal"),
                "tie after loss":a.affected.eq(True) & a.flights.eq(c.flights) & a.cost100.eq(c.cost100),
                "neither policy repairs":~a.solved & ~c.solved,
                "higher cost":a.cost100.gt(c.cost100), "open price":a.solved & ~a.proved}
            for label,sel in groups.items():
                if sel.any():
                    key = a.index[sel][0]
                    for method in ("a","b","c","d","multi"):
                        row = policies[method].loc[key]
                        fields = ["uid","method","affected","status","flights","minimum","historic",
                            "nominal","fresh","flight100","processing100","cost100","lower100",
                            "upper100","refusal_reason","verified_jobs"]
                        examples.append(dict(example=label,farm=key[0],source=key[1],
                                             **{k:row[k] for k in fields}))
    service = x[(x.cause=="service") & (x.method=="a") & x.solved].copy()
    service["image_source"] = np.select(
        [service.historic.gt(0)&service.nominal.gt(0),service.historic.gt(0),
         service.nominal.gt(0),service.affected.eq(False)],
        ["both","historic only","nominal only","already valid"],default="no replay")
    usage = service.groupby("image_source",as_index=False).agg(events=("uid","size"),
            zero_flights=("flights",lambda z:int(z.eq(0).sum())),trips=("flights","sum"),
            historic_jobs=("historic","sum"),nominal_jobs=("nominal","sum"),fresh_jobs=("fresh","sum"))
    return dict(paired_totals=pd.DataFrame(result), flight_pairs=pd.DataFrame(matrix),
                budgets=pd.DataFrame(budget), examples=pd.DataFrame(examples), replay_use=usage,
                plan_components=jobs)


def by_farm(records, tables):
    pairs=tables["pairs"]
    t = pairs[(pairs.cause=="service") & (pairs.left=="a") & (pairs.right=="c")]
    g = t.groupby(["stratum","farm","size","assignment","retention"],as_index=False)
    farm = g.agg(matched=("matched","sum"),only_a=("only_left","sum"),
                 only_c=("only_right","sum"),neither=("neither","sum"),
                 flights_saved=("flights_saved",lambda x:x.sum(min_count=1)),
                 cost100_saved=("cost100_saved",lambda x:x.sum(min_count=1)))
    farm["mean_flights"] = farm.flights_saved/farm.matched.where(farm.matched.gt(0))
    farm["mean_cost"] = farm.cost100_saved/C.COST_SCALE/farm.matched.where(farm.matched.gt(0))
    assert len(farm)==C.P4_N and farm.mean_cost.isna().eq(farm.matched.eq(0)).all()
    assert farm[["matched","only_a","only_c","neither"]].sum(axis=1).eq(len(C.SERVICES)).all()
    assert (farm.only_a-farm.only_c).sum()==int(tables["estimates"].set_index("metric").at["completion","numerator"])
    return farm


def dispatch_check(jobs, records):
    # Conditional on the same paid state. At a fixed number of flights the change
    # in price is the same for every plan, so it cannot change either optimum.
    base = C.CFG["cost"]["variation_dispatch"]
    reduced = C.CFG["cost"]["dispatch"]
    assert 0 <= reduced < base and set((base,reduced))==set(C.DISPATCH_FEES)
    unit = int(round((base-reduced)*C.COST_SCALE))
    valid = records.loc[(records.cause=="service") & records.proved & records.solved,
                        ["uid","affected"]].merge(jobs,on="uid",validate="one_to_one")
    a = valid[valid.method=="a"].set_index(["farm","source"])
    c = valid[valid.method=="c"].set_index(["farm","source"])
    z = a.join(c,how="inner",lsuffix="_a",rsuffix="_c")
    result = z[["uid_a","uid_c","flights_a","flights_c","cost100_a","cost100_c"]].copy()
    result["base_fee"], result["lower_fee"] = base,reduced
    for m in ("a","c"):
        result["reduced100_"+m] = z["cost100_"+m] - unit*z["flights_"+m]
        assert (z["flight100_"+m] >= unit*z["flights_"+m]).all()
    result["saved_flights"] = z.flights_c-z.flights_a
    result["flight_saved100"] = z.flight100_c-z.flight100_a
    result["processing_saved100"] = z.processing100_c-z.processing100_a
    result["saved100"] = z.cost100_c-z.cost100_a
    result["reduced_saved100"] = result.reduced100_c-result.reduced100_a
    assert (result.saved100==result.flight_saved100+result.processing_saved100).all()
    assert (result.reduced_saved100==result.saved100-unit*result.saved_flights).all()
    return result.reset_index()


def _plan_farm(header, batch):
    from baselines import origin
    from confirmation_engine import scene_for, loss_context, check_plan
    from pilot_methods import raw_tier
    from retry_engine import inputs
    from scene import LOSSES
    import config as cfg

    sc, paid, missing = scene_for(header["spec"])
    assert inputs(sc, paid) == header["input"], ("Scene mismatch", header["spec"]["farm"])
    assert missing == header["missing"]
    assert header["paid"] == (None if paid is None else hex(paid))
    contexts = {} if paid is None else {s:loss_context(sc, paid, s) for s in cfg.P4_SOURCES}
    assert contexts == header["sources"]
    tiers, result = {}, []
    for row in batch:
        source, method = row["source"], row["method"]
        ctx = contexts.get(source)
        # This checks every incumbent, including one replaced by a later plan.
        check_plan(sc, paid, ctx, row)
        if paid is None:
            continue
        policy = method if method in cfg.POLICIES else "a"
        blocked = int(ctx["blocked"][policy], 16)
        key = source, blocked
        if key not in tiers:
            tiers[key] = raw_tier(sc, LOSSES.index(source), int(ctx["kept"], 16), blocked)
        tier = tiers[key]
        plans = []
        for event in row["trace"]:
            kind, value = event["kind"], event["value"]
            if kind == "proof":
                assert (value["result"] == "refused") == (tier is None), row["uid"]
            elif kind == "minimum":
                assert value == tier, row["uid"]
            elif kind == "valid":
                assert tier is not None and value["flights"] >= tier, row["uid"]
                plans.append(value)
        if not plans:
            continue
        last = plans[-1]
        added = [sc["jobs"][j] for j in last["jobs"]]
        labels = [origin(job, paid) for job in added]
        assert set(labels) <= {"historic", "nominal", "fresh", "flight"}
        assert method not in ("b","c") or "historic" not in labels
        assert method != "c" or "nominal" not in labels
        flight100 = sum(j["cost"] for j in added if j["kind"] == "trip")
        processing100 = sum(j["cost"] for j in added if j["kind"] == "proc")
        assert labels.count("flight") == last["flights"]
        assert flight100 + processing100 == last["cost100"]
        result.append(dict(uid=row["uid"], farm=row["farm"], source=source, method=method,
            historic=labels.count("historic"), nominal=labels.count("nominal"),
            fresh=labels.count("fresh"), flights=last["flights"], flight100=flight100,
            processing100=processing100, cost100=last["cost100"], incumbents=len(plans)))
    return result


def check_plans(manifest, headers, rows, cache):
    import json
    from pathlib import Path
    import pandas as pd
    from agent import digest, save_text
    from confirmation_engine import finish_block, check_trace

    cache = Path(cache)
    assert manifest["key"] == digest(manifest["plan"])
    entries = manifest["plan"]["farms"]
    assert len(entries) == len(headers)
    assert len(rows) == manifest["plan"]["calls"]
    checked, pos, reused = [], 0, 0
    for i,(entry, header) in enumerate(zip(entries, headers)):
        assert header["key"] == manifest["key"] and header["spec"] == entry["spec"]
        batch = rows[pos:pos+len(entry["runs"])]
        pos += len(batch)
        finish_block(dict(rows=batch), entry)
        solved = []
        for row in batch:
            assert row["input"] == header["input"] and row["host"] == header["host"]
            assert row["start_failed"] == bool(header["missing"])
            check_trace(row)
            if any(e["kind"] == "valid" for e in row["trace"]):
                solved.append(row["uid"])
        path = cache / f"farm_{entry['spec']['farm']:03d}.json"
        key = digest([cache.name, entry, header, batch])
        if path.exists():
            record = json.loads(path.read_text())
            data = record["plans"]
            assert record["sha256"] == digest([key, data]), ("Checkpoint mismatch", path)
            reused += 1
        else:
            data = _plan_farm(header, batch)
            record = dict(plans=data, sha256=digest([key, data]))
            save_text(path, json.dumps(record, allow_nan=False))
        assert [q["uid"] for q in data] == solved
        checked.extend(data)
        if (i+1) % 12 == 0 or i+1 == len(entries):
            print(f"Checked {i+1}/{len(entries)} farms, including {reused} saved checks", flush=True)
    assert pos == len(rows)
    return pd.DataFrame(checked)


def supplementary_check(records, headers, cache):
    """Check each open service price separately with the independent binary formulation."""
    import json
    import time
    import pandas as pd
    import config as C
    import agent
    from scene import LOSSES
    from pilot_methods import binary
    from confirmation_engine import scene_for, E
    unresolved = records.loc[(records.method=="a") & (records.cause=="service")
                             & records.solved & ~records.proved].copy()
    out = []
    for item in unresolved.itertuples():
        h = headers[item.farm]
        sc, paid, missing = scene_for(h["spec"])
        assert not missing and E.inputs(sc,paid)==item.input==h["input"]
        context = h["sources"][item.source]
        keep, blocked = int(context["kept"],16), int(context["blocked"]["a"],16)
        def compute():
            start = time.perf_counter()
            value = binary(sc,LOSSES.index(item.source),keep,blocked,
                           seconds=C.P3_LIMIT,flight_limit=C.MAX_NEW_FLIGHTS)
            return dict(uid=item.uid, seconds=C.P3_LIMIT, result=value, runtime=E.identity(),
                        wall=time.perf_counter()-start)
        def validate(extra):
            assert extra["uid"]==item.uid and extra["seconds"]==C.P3_LIMIT
            val = extra["result"]
            assert val["mip_status"]!="infeasible", "Conflict with a verified plan"
            if "mip_jobs" in val:
                jobs = val["mip_jobs"]
                assert list(sorted(set(jobs)))==jobs and all(0<=j<len(sc["jobs"]) for j in jobs)
                from repair import mask
                from pilot_scene import verify_plan
                chosen = mask(jobs)
                assert not chosen & (paid|blocked)
                assert sum(sc["jobs"][j]["cost"] for j in jobs)==val["mip_cost"]
                assert sum(sc["jobs"][j]["kind"]=="trip" for j in jobs)==val["mip_trips"]
                assert item.minimum <= val["mip_trips"] <= C.MAX_NEW_FLIGHTS
                assert verify_plan(sc,LOSSES.index(item.source),keep|chosen)
            if val["mip_status"]=="optimal":
                assert val["mip_trips"]==item.minimum
                assert item.lower100<=val["mip_cost"]<=item.upper100
        extra, reused = agent.checkpoint(cache,"followup",item.uid,compute,validate)
        val = extra["result"]
        out.append(dict(uid=item.uid, limit_s=extra["seconds"], minimum_flights=int(item.minimum),
                        frozen_lower100=item.lower100, frozen_upper100=item.upper100,
                        later_status=val["mip_status"], later_flights=val.get("mip_trips"),
                        later_candidate100=val.get("mip_cost"), later_gap=val.get("mip_gap"),
                        later_jobs=json.dumps(val.get("mip_jobs")), runtime=json.dumps(extra["runtime"])))
    return pd.DataFrame(out)
