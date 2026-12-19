"""Separate execution sample, one checked checkpoint per farm."""
import json
import time
import platform
from pathlib import Path
import numpy as np
import pandas as pd
import config as C
import execution_events as E
import execution_replay as audit
import execution_report as report
from scene import seed_of
from agent import digest, save_text
from confirmation_engine import scene_for, write_once, validate_publication, contract as confirmation_contract
from retry_engine import inputs
from study_freeze import verify, sha

STAGE = "07_execution"
STORE, REPORTS = C.DATA/STAGE, C.REPORTS/STAGE
PROTOCOL = C.DOCS/"execution_07.md"
INDEX06 = C.REPORTS/"06_confirmation"/"checksums.json"
CHECK06 = "bc712e592c9686e2892107b38904735964ad4e77b8314a3cc844b8632fd3af82"
COMMIT06 = "5e2c70514299814f890bfdf00cc405293bb88500"
TEST = C.TESTS/"test_execution.py"
MODULES = ("execution_planner","execution_events","execution_replay","execution_report","execution_stress")
HEIGHT = 4.0


def verify_inputs():
    assert __debug__ and sha(INDEX06)==CHECK06
    previous = json.loads(INDEX06.read_text())
    frozen = verify()
    assert frozen["id"]==previous["freeze"]
    assert all(sha(C.REPO_DIR/k)==v for k,v in previous["files"].items())
    proof = validate_publication(confirmation_contract(frozen["id"])[0])
    assert proof["id"]==previous["confirmed"]
    assert C.NS_STRESS_V3 == frozen["record"]["stress"]
    assert C.NS_STRESS_V3 not in [C.NS_TEST_V3,*frozen["record"]["excluded_namespaces"]]
    assert C.P4_STRESS_N == frozen["record"]["stress_farms"]
    assert len(C.P4_STRATA)==8 and C.P4_STRESS_N==48 and C.P4_STRESS_REPLICATES==3
    assert C.MAX_NEW_FLIGHTS==2 and C.P4_TRIP_SUCCESS==.85 and C.P4_PROCESS_SUCCESS==.90
    return previous


def farm_list():
    per = C.P4_STRESS_N//len(C.P4_STRATA)
    farms = []
    for i in range(C.P4_STRESS_N):
        st,rep = divmod(i,per)
        n,r,a = C.P4_STRATA[st]
        seeds = {k:seed_of(C.NS_STRESS_V3,st,rep,k) for k in C.P3_STREAMS}
        farms.append(dict(farm=i,stratum=st,rep=rep,size=n,retention=r,assignment=a,seeds=seeds))
    values = [s for f in farms for s in f["seeds"].values()]
    assert len(values)==len(set(values))
    return farms


def tasks(spec):
    farm = spec["farm"]
    for source in C.SERVICES:
        for stream in range(C.P4_STRESS_REPLICATES):
            for scenario in report.SCENARIOS:
                for method in report.METHODS:
                    yield dict(farm=farm,stratum=spec["stratum"],source=source,stream=stream,
                               scenario=scenario,method=method,
                               uid=f"{farm:02d}_{source}_{stream}_{scenario}_{method}")


def contract():
    previous = verify_inputs()
    farms = farm_list()
    order = [t["uid"] for spec in farms for t in tasks(spec)]
    assert len(set(order))==len(order)==6912
    code = [C.SRC/(m+".py") for m in MODULES]+[TEST,PROTOCOL]
    design = dict(previous=COMMIT06,release06=CHECK06,release05=previous["confirmed"],
        freeze=previous["freeze"],namespace=C.NS_STRESS_V3,farms=farms,
        codes={str(p.relative_to(C.REPO_DIR)):sha(p) for p in code},
        stream_count=C.P4_STRESS_REPLICATES,scenarios=list(report.SCENARIOS),methods=list(report.METHODS),
        trip_success=C.P4_TRIP_SUCCESS,processing_success=C.P4_PROCESS_SUCCESS,
        max_dispatches=C.MAX_NEW_FLIGHTS,screen_height=HEIGHT,price_cap=C.PRICE_CAP,
        draws=C.P3_DRAWS,bootstrap_seed=C.P3_SEED,episodes=len(order),order_hash=digest(order))
    return dict(key=digest(design),design=design)


def run_farm(spec):
    start = time.perf_counter()
    sc,paid,missing = scene_for(spec)
    world = E.World(sc,paid,HEIGHT) if paid is not None else None
    seed = spec["seeds"]["outcomes"]
    block = dict(spec=spec,input=inputs(sc,paid),paid=hex(paid) if paid is not None else None,
                 missing=missing,screen_removed=world.removed if world is not None else None,
                 python=platform.python_version(),numpy=np.__version__,episodes=[])
    for task in tasks(spec):
        record = E.episode(world,task,seed)
        audit.replay(world,task,seed,record)
        block["episodes"].append(record)
    assert block["input"]==inputs(sc,paid)
    block["compute_s"] = time.perf_counter()-start
    return block


def validate(block,spec):
    assert block["spec"]==spec and bool(block["missing"])==(block["paid"] is None)
    roster = list(tasks(spec))
    assert len(block["episodes"])==len(roster)
    for rec,t in zip(block["episodes"],roster):
        row = rec["row"]
        assert all(row[k]==v for k,v in t.items())
        receipts = rec["receipts"]
        assert len(receipts)==row["flights"]+row["processing"]==len({r["job"] for r in receipts})
        assert sum(r["cost100"] for r in receipts)==row["cost100"]
        assert all(r["episode"]==t["uid"] for r in receipts)
        assert row["changed"] == (t["scenario"]=="registry" and bool(receipts))
        assert row["status"]=="start_failure" if block["paid"] is None else row["status"]!="start_failure"
        if rec["final"] is not None:
            assert row["complete"] == (rec["final"]["missing"]==0)
            assert row["flights"]+rec["final"]["left"]==C.MAX_NEW_FLIGHTS
        else:
            assert block["paid"] is None


def checkpoint(spec, key):
    path = STORE/key/f"farm_{spec['farm']:02d}.json"
    if path.exists():
        item = json.loads(path.read_text())
        block = item["block"]
        assert item["key"]==key and item["digest"]==digest([key,block]),path
        validate(block,spec)
        return block,True
    block = run_farm(spec)
    validate(block,spec)
    write_once(path,encode(dict(key=key,digest=digest([key,block]),block=block)))
    return block,False


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n"



def release_check(manifest):
    index = json.loads((REPORTS/"checksums.json").read_text())
    assert index["key"]==manifest["key"]==digest(manifest["design"])
    assert index["id"]==digest([index["key"],index["files"]])
    assert {"manifest.json","summary.md","episodes.csv","inputs.json","estimates.csv",
            "contrasts.csv","method_counts.csv","decisions.csv","results.json",
            *(s+".jsonl" for s in report.SCENARIOS)} <= set(index["files"])
    for name,h in index["files"].items():
        assert Path(name).name==name and sha(REPORTS/name)==h,name
    assert json.loads((REPORTS/"manifest.json").read_text())==manifest
    return index


def publish(manifest, blocks):
    rows, decisions, headers = [], [], []
    files = {"manifest.json":sha(REPORTS/"manifest.json")}
    def save(name,text):
        p = REPORTS/name
        write_once(p,text)
        files[name] = sha(p)
    for b in blocks:
        headers.append({k:v for k,v in b.items() if k!="episodes"})
        for rec in b["episodes"]:
            row = rec["row"]
            rows.append(row)
            for decision in rec["choices"]:
                decisions.append(dict(uid=row["uid"],**decision))
    assert digest([row["uid"] for row in rows])==manifest["design"]["order_hash"]
    tables,body = report.summarize(rows)
    tables["episodes"] = pd.DataFrame(rows)
    tables["decisions"] = pd.DataFrame(decisions,columns=["uid","step","version","left","missing",
                                          "status","tier","cost100","lower100","jobs"])
    assert sum(tables["method_counts"].scheduled)==len(rows)==manifest["design"]["episodes"]
    summary = dict(key=manifest["key"],episodes=len(rows),farms=len(headers),
        invalid_farms=sum(h["paid"] is None for h in headers),
        receipts=sum(r["flights"]+r["processing"] for r in rows),
        failed_flights=sum(r["failed_trips"] for r in rows),
        failed_processing=sum(r["failed_processing"] for r in rows),
        open_price_decisions=sum(p["status"]=="incumbent" for p in decisions),
        compute_seconds=sum(b["compute_s"] for b in blocks))
    save("inputs.json",encode(headers))
    for scenario in report.SCENARIOS:
        text = "".join(encode(rec) for b in blocks for rec in b["episodes"]
                       if rec["row"]["scenario"]==scenario)
        save(scenario+".jsonl",text)
    for name,df in tables.items():
        save(name+".csv",df.to_csv(index=False,lineterminator="\n"))
    body += f"""
## Evidence and limits

Replayed {summary['receipts']:,} action receipts against the registry and checked the stopping state.
The run retained {summary['invalid_farms']} invalid nominal starts. There were {summary['open_price_decisions']} planning decisions with a verified candidate and an unproved price. A proved minimum applies only to its current state and remaining flight budget.

Read the [simulation rules](../../docs/execution_07.md) for the assumptions. The per-scenario JSON lines contain the plans, checked receipts and final masks. The four scenarios use the same farms and may not be added as independent samples. These are simulated executions under declared probabilities. No physical aircraft or external service was used.
"""
    save("summary.md",body)
    save("results.json",json.dumps(summary,indent=2,allow_nan=False)+"\n")
    index = dict(key=manifest["key"],files=files,id=digest([manifest["key"],files]))
    write_once(REPORTS/"checksums.json",encode(index))
    return release_check(manifest)


def run(manifest):
    from threadpoolctl import threadpool_limits
    assert manifest==contract()
    key = manifest["key"]
    write_once(REPORTS/"manifest.json",encode(manifest))
    if (REPORTS/"checksums.json").exists():
        saved = release_check(manifest)
        print("Verified saved execution study",saved["id"])
        return saved
    blocks = []
    start = time.perf_counter()
    reused = 0
    with threadpool_limits(limits=1):
        for spec in manifest["design"]["farms"]:
            try:
                block,cached = checkpoint(spec,key)
            except Exception as exc:
                path = STORE/key/"conflicts"/f"farm_{spec['farm']:02d}_{time.time_ns()}.json"
                save_text(path,encode(dict(farm=spec,error=repr(exc),key=key)))
                raise
            reused += int(cached)
            blocks.append(block)
            print(f"{len(blocks):2d}/{C.P4_STRESS_N} farms | {reused} reused | "
                  f"{(time.perf_counter()-start)/60:.2f} min",flush=True)
    for b,spec in zip(blocks,manifest["design"]["farms"]):
        saved = json.loads((STORE/key/f"farm_{spec['farm']:02d}.json").read_text())
        assert saved["key"]==key and saved["block"]==b and saved["digest"]==digest([key,b])
    assert manifest==contract()
    return publish(manifest,blocks)
