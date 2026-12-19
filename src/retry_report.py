"""Rebuild pilot summaries without opening the test namespace."""
import json, math
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import pandas as pd
import config as C
from agent import digest,save_text
from retry_engine import contract,identity,check_group,filehash

def load():
    plan=contract()
    key=digest(plan)
    folder=C.P3B_DATA/key
    index=json.loads((folder/"index.json").read_text())
    assert index["runtime"]==identity()
    assert digest(json.loads((folder/"manifest.json").read_text()))==key
    tasks=[r for f in plan["farms"] for r in f["runs"]]
    assert len(tasks)==len(index["paths"])==len(set(index["paths"]))
    rows=[]; inputs=[]
    for farm in plan["farms"]:
        n=farm["spec"]["farm"]
        head=json.loads((folder/f"farm_{n:02d}"/"header.json").read_text())
        assert head["spec"]==farm["spec"] and head["runtime"]==index["runtime"]
        inputs.append(head)
    for t,path in zip(tasks,index["paths"]):
        record=json.loads((folder/path).read_text())
        row=record["row"]
        assert digest(row)==record["sha256"] and row["contract"]==key
        assert all(row[k]==v for k,v in t.items())
        assert row["input"]==inputs[t["farm"]]["input"]
        assert row["start_failed"]==bool(inputs[t["farm"]]["missing"])
        times=[x["t"] for x in row["trace"]]
        assert times==sorted(times) and all(0<=s<=row["elapsed"] for s in times)
        rows.append(dict(**row,output_hash=record["sha256"]))
    for farm in plan["farms"]:
        for source in {r["source"] for r in farm["runs"]}:
            rr=[r for r in rows if r["farm"]==farm["spec"]["farm"] and r["source"]==source]
            assert len({r["host"] for r in rr})==1
            check_group(rr)
    return plan,key,index["runtime"],inputs,rows

def at(row,deadline):
    trace=[e for e in row["trace"] if e["t"]<=deadline]
    def marks(label):return [e for e in trace if e["kind"]==label]
    valid,minimum,proof=marks("valid"),marks("minimum"),marks("proof")
    started=not row["start_failed"]
    done=started and not row["timeout"] and row["elapsed"]<=deadline
    last=valid[-1]["value"] if valid else {}
    status=("start failure" if not started else proof[-1]["value"]["result"] if proof else
            "verified" if valid else "censored" if not done else
            "greedy refusal" if row["method"] in ("d","multi") else "open")
    return dict(**{k:v for k,v in row.items() if k!="trace"},
        cause="service" if row["source"] in C.SERVICES else "camera",
        deadline=deadline,status=status,solved=bool(valid),proved=bool(proof),
        flights=last.get("flights"),cost100=last.get("cost100"),
        first_s=valid[0]["t"] if valid else None,minimum_s=minimum[0]["t"] if minimum else None,
        minimum=minimum[0]["value"] if minimum else None,
        proof_s=proof[-1]["t"] if proof else None,
        cost_proof_s=proof[-1]["t"] if proof and valid else None,
        censored=started and not done and not proof,
        capped_s=min(row["elapsed"],deadline) if started else None)

def deadlines(df):
    out=[]
    eligible=[]
    for limit in C.P3_DEADLINES:
        service=df[(df.deadline==limit)&(df.cause=="service")&(df.repeat==0)]
        ok=True
        for m in C.P3_METHODS:
            for size in [0,*C.P3_LAYOUTS]:
                subset=service[service.method==m]
                if size:subset=subset[subset["size"]==size]
                started=subset[~subset.start_failed]
                rate=started.proved.mean()
                needed=C.P3_RATES[int(bool(size))]
                if m in ("a","b","c") and not rate>=needed:ok=False
                out.append(dict(deadline=limit,method=m,panels=size or "all",scheduled=len(subset),
                    starts=len(started),proved=int(started.proved.sum()),proof_rate=rate,
                    verified=int(started.solved.sum()),censored=int(started.censored.sum()),
                    required=needed if m in ("a","b","c") else None))
        if ok:eligible.append(limit)
    return pd.DataFrame(out),min(eligible,default=None)

def timing(df):
    rows=[]
    for (cause,size,method),g in df[df.repeat==0].groupby(["cause","size","method"]):
        started=g[~g.start_failed]
        rows.append(dict(cause=cause,panels=size,method=method,scheduled=len(g),attempts=len(started),
            invalid_starts=int(g.start_failed.sum()),proof_rate=started.proved.mean(),
            verified_rate=started.solved.mean(),timeouts=int(started.timeout.sum()),
            censored=int(started.censored.sum()),median_capped_s=started.capped_s.median(),
            p90_capped_s=started.capped_s.quantile(.9),median_first_s=started.first_s.dropna().median(),
            median_proof_s=started.proof_s.dropna().median()))
    return pd.DataFrame(rows)

def paired(df):
    keys=["stratum","farm","source","cause","size"]
    main=df[df.repeat==0].set_index(keys+["method"]).sort_index()
    assert not main.index.has_duplicates
    a=main.xs("a",level="method")
    rows=[]
    for method in C.P3_METHODS:
        if method=="a":continue
        b=main.xs(method,level="method")
        assert a.index.equals(b.index)
        both=a.solved & b.solved
        r=pd.DataFrame(dict(rival=method,start_failed=a.start_failed,matched=both,
          a_only=a.solved & ~b.solved,other_only=~a.solved & b.solved,neither=~a.solved & ~b.solved,
          both_optimal=both&a.proved&b.proved,flights_saved=b.flights-a.flights,
          cost_saved=(b.cost100-a.cost100)/C.COST_SCALE,
          rival_cheaper=both&(b.cost100<a.cost100),rival_faster=both&(b.first_s<a.first_s),
          a_solved=a.solved,extra_flights=both&(b.flights>a.flights),
          missed=a.solved&(b.status=="greedy refusal"),timed_out_against_valid=a.solved&~b.solved&b.censored,
          both_proved=a.proved&b.proved,rival_proof_faster=(b.proof_s<a.proof_s),
          proof_time_difference_s=b.proof_s-a.proof_s))
        rows.append(r.reset_index())
    return pd.concat(rows,ignore_index=True)

def contrasts(pairs):
    return pairs.groupby(["cause","rival"]).agg(
        events=("farm","size"),shared=("matched","sum"),shared_optimal=("both_optimal","sum"),
        a_only=("a_only","sum"),other_only=("other_only","sum"),neither=("neither","sum"),
        mean_flights_saved=("flights_saved","mean"),mean_cost_saved=("cost_saved","mean"),
        exact_solved=("a_solved","sum"),missed=("missed","sum"),extra_flights=("extra_flights","sum"),
        rival_timeout_no_plan=("timed_out_against_valid","sum"),rival_cheaper=("rival_cheaper","sum"),
        rival_first_faster=("rival_faster","sum"),both_proved=("both_proved","sum"),
        rival_proof_faster=("rival_proof_faster","sum"),mean_proof_delta=("proof_time_difference_s","mean")).reset_index()

def precision(pairs):
    svc=pairs[pairs.cause=="service"]
    c=svc[svc.rival=="c"].sort_values(["farm","source"])
    d=svc[svc.rival=="d"].sort_values(["farm","source"])
    assert c[["farm","source"]].values.tolist()==d[["farm","source"]].values.tolist()
    # A single array of farm indices carries all events, policies and endpoints.
    data=pd.DataFrame(dict(farm=c.farm.values,stratum=c.stratum.values,
        flights=c.flights_saved.fillna(0).values,cost=c.cost_saved.fillna(0).values,
        matched=c.matched.astype(int).values,completion=c.a_only.astype(int).values-c.other_only.astype(int).values,
        scheduled=1,greedy=(d.missed|d.extra_flights|d.timed_out_against_valid).astype(int).values,
        solved=d.a_solved.astype(int).values))
    farms=data.groupby(["stratum","farm"]).sum().reset_index()
    rng=np.random.default_rng(C.P3_SEED)
    take=np.concatenate([rng.choice(g.index.to_numpy(),size=(C.P3_DRAWS,len(g)),replace=True)
                         for _,g in farms.groupby("stratum")],axis=1)
    output=[]
    for name,den in (("flights","matched"),("cost","matched"),("completion","scheduled"),("greedy","solved")):
        num=farms[name].values[take].sum(1)
        base=farms[den].values[take].sum(1)
        values=num[base>0]/base[base>0]
        s=values.std(ddof=1) if len(values)>1 else np.nan
        target=C.P3_TARGETS[name]
        required=len(farms)*(1.96*s/target)**2
        output.append(dict(metric=name,numerator=farms[name].sum(),denominator=farms[den].sum(),
             estimate=farms[name].sum()/farms[den].sum() if farms[den].sum() else np.nan,
             bootstrap_sd=s,undefined=int((base==0).sum()),undefined_share=float((base==0).mean()),
             target=target,raw_required=required))
    stats=pd.DataFrame(output)
    strata=farms.stratum.nunique()
    size=None if (stats.undefined_share>C.P3_UNDEFINED).any() or stats.raw_required.isna().any() else (
        math.ceil(max(C.P3_MIN,stats.raw_required.max())/strata)*strata)
    return stats,size

def repeated(df):
    keys=["farm","source","method","size"]
    twin=df[df.repeat==1].merge(df[df.repeat==0],on=keys,suffixes=("_repeat","_main"),validate="one_to_one")
    assert len(twin)==C.P3_PER*len(C.P3_REPEATS)*len(C.P3_LAYOUTS)*len(C.CFG["retention"])*len(C.CFG["concentration"])
    twin["difference_s"]=twin.capped_s_repeat-twin.capped_s_main
    return twin[keys+["status_main","status_repeat","capped_s_main","capped_s_repeat","difference_s"]]

def evaluate(regression):
    plan,key,rt,inputs,rows=load()
    frames=pd.DataFrame([at(row,t) for t in C.P3_DEADLINES for row in rows])
    gates,deadline=deadlines(frames)
    full=frames[frames.deadline==C.P3_LIMIT].copy()
    selected=frames[frames.deadline==(deadline or C.P3_LIMIT)].copy()
    comparisons=paired(selected)
    cap_pairs=paired(full)
    stats,size=precision(comparisons)
    totals=contrasts(comparisons)
    both=contrasts(cap_pairs)
    noise=repeated(full)
    schedule=timing(selected)
    by_time=pd.concat([timing(g).assign(deadline=t) for t,g in frames.groupby("deadline")],ignore_index=True)
    started=full[~full.start_failed]
    refs=cap_pairs[(cap_pairs.rival.isin(["binary","scan"]))&~cap_pairs.start_failed]
    # Unfinished references and unsettled optimality stay visible even at shorter limits.
    issue=full[full.start_failed | full.timeout | full.status.isin(["open","greedy refusal","censored"])]
    pilot_digest=digest([r["output_hash"] for r in rows])
    analysis_hash=filehash(Path(__file__))
    assert regression.uid.is_unique and len(regression) == len(C.P3B_REGRESSION)
    regression_hash = digest(regression.to_csv(index=False))
    version=digest([key,pilot_digest,analysis_hash,regression_hash])
    folder=C.P3B_REPORTS/version
    def emit(name,body):
        path=folder/name
        if not path.exists() or path.read_text()!=body:save_text(path,body)
    tables={"regression":regression,"open_reference_checks":pd.concat([trace_comparison(full),trace_comparison(selected)]).drop_duplicates(),"runs":full,"deadlines":gates,"timing":by_time,"unresolved":issue,"repeats":noise,
            "event_comparisons":comparisons,"contrasts":totals,"precision":stats,
            "ceiling_comparisons":cap_pairs,"ceiling_contrasts":both,
            "selected":selected,"candidate_events":frames}
    for name,data in tables.items():
        emit(name+".csv",data.to_csv(index=False,float_format="%.10g"))
    emit("README.md","# REFLY timing pilot | Reading the results\n\nStart with decision.md, then read precision.csv and contrasts.csv. These are pilot measurements from simulated farms. They are for planning and provide no evidence of physical drone operation. A verified result is a proposed repair under successful execution.\n\n## Case and method identifiers\n\n- The manifest lists 32 farms, 96 service events and 32 camera events. For every event, policies start from identical paid jobs. The original seven-method comparison contributes 896 slots. Another 96 reverse-order repeats measure timing noise on P0. Never count those repeats as new events.\n- a permits both forms of replay. b disables historic replay. c keeps valid derivatives but allows new processing only on newly flown frames. d is the trip-aware greedy policy. multi explores up to three distinct first choices. binary is the independent raw-pair mixed-integer model. scan exhaustively checks trip sets using one bit per panel. The two references use a's action set.\n- For the exact methods, eligible products and paid jobs are filtered after the timer starts. The binary model removes panels already backed by a paid pair. It still reconstructs the raw-pair geometry from the independently verified visibility data. Single- and two-flight enumeration share pricing with scan. A simple upper bound from a verified incumbent can survive a timeout.\n- The second visibility implementation reconstructs the panel corners in common scene preparation. Final validation uses the verified visibility matrix, independent angles and the selected jobs. Flight count takes priority over incremental cost. All costs are synthetic. Fields ending in 100 are integer hundredths.\n\n## Changes since 03\n\nOnly the enumerators a, b, c and scan use the new pricing reductions. The new seed namespace is independent of the previous pilot. See regression.csv for six old failures checked separately. Do not combine those rows with the fresh measurements.\n\n## Files\n\n| File | Contents |\n|---|---|\n| manifest.json, inputs.json | Code digests, seed streams, order, farm specifications, original paid state as a bit mask, input digests and environment. Job IDs follow the deterministic scene order. |\n| traces.jsonl | One checked record per scheduled measurement. Includes solver statuses, reported bounds, job sets, conflicts when available and timestamps. The hash covers the record before the output_hash field was added. |\n| runs.csv | Raw 30-second outcomes including repeats. elapsed measures wall time from the solver start, excluding process setup and storage. A hard timeout is charged the full limit. |\n| candidate_events.csv, selected.csv | Deadline snapshots from trace prefixes. elapsed and timeout retain the full-run measurements. For each candidate use capped_s, censored, status, first_s, proof_s, flights and cost100. A later incumbent never substitutes for the one available by that deadline. |\n| deadlines.csv | Proof rates over started service events. A valid negative proof counts as a decision. The greedy methods need no proof and have no gate. |\n| timing.csv, repeats.csv | Per-layout timings at each candidate deadline, counts and reverse-order timing differences. Capped medians include censored observations. Proof times use only closed cases. |\n| event_comparisons.csv, contrasts.csv | Event records and paired summaries at the chosen deadline, or at the ceiling if no deadline passed. Positive savings mean fewer flights or lower cost for a. Rival speed counts are restricted to joint successes or joint proofs, as labelled. |\n| ceiling_comparisons.csv, ceiling_contrasts.csv | Same comparison at the complete 30-second ceiling. |\n| unresolved.csv | Invalid starts, open or censored runs and heuristic refusals at the ceiling. Blank costs are undefined. A verified incumbent is distinct from a proof of optimality. |\n| precision.csv | Farm-cluster bootstrap estimates, missing draws and unrounded study sizes. Missed or longer greedy plans include timed-out opportunities with no proposal for the operational precision endpoint. |\n| decision.json, decision.md | Provisional choices, hold reasons, assumptions and scope. The timing pilot never launches confirmation. |\n| checksums.json | SHA-256 for every other report file. |\n\nopen_reference_checks.csv compares open results from a, binary and scan against any closed like-for-like result at the same deadline. External agreement never changes the measured proof status.\n\nThe same notebook creates a separate report directory for each combination of code, analysis and measurements. A new CPU configuration can change the timing choices. Keep the version from the intended execution environment as the basis for the study.\n")
    emit("manifest.json",json.dumps(plan,indent=1))
    emit("inputs.json",json.dumps(inputs,indent=1))
    emit("traces.jsonl","".join(json.dumps(row,allow_nan=False)+"\n" for row in rows))
    flags=[]
    if not regression.checked.all():
        flags.append("At least one earlier pricing case needs further verification. Inspect regression.csv.")
    if deadline is None:flags.append("No candidate meets the three proof-rate gates. Improve the search and use a new timing namespace.")
    if size is None:flags.append("Insufficient bootstrap support. Extend by eight new timing farms before sizing.")
    if any(not ((refs.rival==m)&refs.both_proved).any() for m in ("scan","binary")):
        flags.append("At least one independent comparison has no joint proof.")
    if full.start_failed.all():flags.append("No valid starting missions.")
    release="HOLD" if flags else "PROVISIONAL"
    target=deadline if deadline is not None else C.P3_LIMIT
    # Estimate core confirmation for all seven methods and all seven sources, excluding repeats.
    estimates=selected[(selected.repeat==0)&~selected.start_failed].groupby(["cause","method"]).capped_s.mean()
    hours=None
    if size and deadline and len(estimates)==len(C.CAUSES)*len(C.P3_METHODS):
        hours=size*sum(len(src)*estimates.loc[cause].sum() for src,cause in
                        [(C.CAMERAS,"camera"),(C.SERVICES,"service")])/3600
        hours=float(hours)
    freeze=dict(status=release,flags=flags,deadline=deadline,precision_size=size,estimated_compute_hours=hours,
                namespace=C.NS_TIMING_RETRY,contract=key,measurements=pilot_digest,analysis=analysis_hash,
                version=version,prior=regression.prior.iloc[0],regression_digest=regression_hash,platform=rt,bootstrap_seed=C.P3_SEED,draws=C.P3_DRAWS,
                started=len(started),timeouts=int(full.timeout.sum()),attempts=len(full))
    emit("decision.json",json.dumps(freeze,indent=2))
    svc=totals[totals.cause=="service"].set_index("rival")
    ref=svc.loc["c"]
    def fmt(x):
        return f"{x:.3f}" if pd.notna(x) else "undefined"
    def greedy_note(m):
        s=svc.loc[m]
        return f'{int(s.missed)} missed repairs, {int(s.extra_flights)} cases with extra flights and {int(s.rival_timeout_no_plan)} censored cases without a plan'
    text=[
        "# REFLY · Timing pilot 03b decision", "",
        f"**{release}** · {len(inputs)} synthetic farms · {len(rows)} scheduled measurements · {len(started)} starts.",
        "These measurements inform the study design. They provide no independent confirmation. No test farms were generated.",
        "", "## Prior cases","",
        f"The Colab run of 03 stopped on HOLD. The original measurements stay unchanged. The separate regression check matched {int(regression.checked.sum())} of {len(regression)} prices to an independent solver with the same action set.",
        f"Regression input version — {regression.prior.iloc[0]}. These cases contribute no fresh observations.",
        "Only the exact enumerators use the reduced processing search. Each run starts with an empty cache. Both greedy policies and the binary reference keep their earlier implementations.",
        "", "## Resource choices","",
        f"Selected deadline in seconds — {deadline if deadline else 'none'}. Provisional number of farms — {size if size else 'undetermined'}.",
        *flags,
        f"At the full ceiling, {int(full.timeout.sum())} workers timed out. {int(full.start_failed.sum())} scheduled measurements had no valid initial mission.",
        f"Estimated timed CPU hours for all seven methods on seven source withdrawals per confirmation farm — {fmt(hours)}. Add scene generation, worker startup, file operations, stress tests and separate sensitivity runs.",
        "The estimate scales the observed mean capped time within each source type. Colab hardware and runtime availability can change it.",
        "", "## Development comparisons","",
        f"At {target} seconds, the service comparison with reassign-and-refly had {int(ref.shared)} joint verified plans, including {int(ref.shared_optimal)} joint cost proofs. The mean paired savings were {fmt(ref.mean_flights_saved)} flights and {fmt(ref.mean_cost_saved)} synthetic cost units.",
        f"REFLY alone returned a plan on {int(ref.a_only)} events. Reassign-and-refly alone did so on {int(ref.other_only)} events. Both lacked a plan on {int(ref.neither)} events.",
        f"The original greedy rival recorded {greedy_note('d')}. The three-start variant recorded {greedy_note('multi')}. Both remain in the study.",
        "A valid incumbent can have an open price. A missed repair requires a greedy refusal with an available verified REFLY plan. A deadline without a plan remains a separate operational failure.",
        "","## Reference checks",""]
    for m in ("binary","scan"):
        q=refs[refs.rival==m]
        text.append(f"- {m} agreed on all {int(q.both_proved.sum())} jointly closed cases out of {len(q)} started paired events at the ceiling. It reached proof earlier on {int(q.rival_proof_faster.sum())}.")
    text.extend(["", "## Rules for the next stage","",
        "Use the paired service flight and cost differences on joint verified successes. Report exclusive recoveries and the full denominator. For a minimum-cost claim require both proofs.",
        "Use the original greedy policy as the main rival. Run the three-start method and direct references under the same deadline. Compare the two-flight actions separately from any unrestricted sensitivity.",
        "Keep all eight strata balanced and resample whole farms. The sample-size calculation uses the four specified precision targets. A zero pilot variance does not guarantee a precise test estimate.",
        "Retain invalid starts and unresolved cases. Keep repeats out of the effect estimates. The timed worker includes loss-specific compilation, search and validation. Angular visibility is independently rebuilt in shared scene preparation.",
        "Preserve the manifest and balanced method rotation. The process records the first verified proposal it can expose. The binary solver exposes its incumbent only on return. A hard-killed call can therefore have no recorded incumbent.",
        "Review unmatched references, censored records, effect sizes and compute feasibility before a separate confirmation notebook. A provisional choice is not authorisation to open the test split.",
        "", "## Reproducibility","",f"Timing namespace — {C.NS_TIMING_RETRY}. Reserved namespaces — {C.NS_TEST_V3} and {C.NS_STRESS_V3}.",
        f"Measurement contract — {key}",f"Source of analysis — retry_report.py, SHA-256 {analysis_hash}",
        f"Earlier case checks — regression.csv, digest {regression_hash}",
        f"Result ID — {version}",f"Tables and traces — reports/03b_timing/{version}/",""])
    body="\n\n".join(t for t in text if t)
    emit("decision.md",body+"\n")
    files={p.name:filehash(p) for p in sorted(folder.iterdir()) if p.is_file() and p.name!="checksums.json"}
    emit("checksums.json",json.dumps(files,indent=2))
    save_text(C.P3B_DECISIONS/(version+".md"),body+"\n")
    marker=f"<!-- timing-{version} -->"
    original=C.DESIGN_LOG.read_text()
    if marker not in original:
        note=f"""## Timing pilot 03b · {datetime.now(timezone.utc).date()} UTC

{marker}

The earlier Colab pilot stopped on HOLD with 91 of 96 service proofs and 43 of 48 on the larger layout. Six old pricing cases were checked separately. The revised enumerators keep the least expensive eligible product per raw, extract mandatory jobs, remove implied requirements and solve independent job groups. The row scan shares these reductions. The raw-pair model and the greedy policies remain unchanged.

{release}. Deadline in seconds — {deadline or 'undetermined'}. Provisional farms — {size or 'undetermined'}. Pilot namespace — {C.NS_TIMING_RETRY}. Confirmation and stress namespaces remain reserved. No confirmation cases opened.

[Decision, proof rules and exclusions](03b_timing/{version}.md) · [Order, streams and code digests](../reports/03b_timing/{version}/manifest.json) · [Precision estimates](../reports/03b_timing/{version}/precision.csv).
"""
        save_text(C.DESIGN_LOG,original.rstrip()+"\n\n"+note)
    print(body)
    return folder,tables,freeze

def trace_comparison(df):
    # Only compare like action sets. External agreement does not promote the timed result.
    keys=["farm","source","repeat"]
    core=df[df.method.isin(C.P3_REPEATS)]
    out=[]
    for _,g in core.groupby(keys):
        assert set(g.method)==set(C.P3_REPEATS)
        for r in g.itertuples():
            if r.start_failed or r.proved: continue
            rivals=g[(g.method!=r.method)&g.proved]
            finding="no closed reference"
            if len(rivals):
                ref=rivals.iloc[0]
                if ref.status=="refused":
                    assert not r.solved
                    finding="reference refusal"
                elif not r.solved:
                    finding="no plan before deadline"
                elif r.flights==ref.flights and r.cost100==ref.cost100:
                    finding="incumbent matches optimum"
                else:
                    assert (r.flights,r.cost100)>(ref.flights,ref.cost100)
                    finding="incumbent above optimum"
            out.append([r.uid,r.deadline,r.method,r.solved,r.flights,r.cost100,",".join(rivals.method),finding])
    return pd.DataFrame(out,columns=["uid","deadline","method","verified","flights","cost100","closed_references","comparison"])
