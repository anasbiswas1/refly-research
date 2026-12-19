"""Separate, resumable sensitivity results on the committed service population."""
import os
import config as C
if __name__=="__main__":
    for name in C.P3_THREADS:
        os.environ[name]="1"
import json

import platform
import time
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, as_completed
import scipy
import numpy as np
import pandas as pd
from agent import digest,save_text
from study_freeze import sha
from confirmation_engine import scene_for,loss_context,write_once,encode
from retry_engine import inputs
from scene import LOSSES
import execution_stress as stress
import sensitivity as model

STAGE="09_sensitivity"
REPORTS,DATA=C.REPORTS/STAGE,C.DATA/STAGE
PROTOCOL=C.DOCS/"sensitivity_09.md"
TEST=C.TESTS/"test_sensitivity.py"
P08=C.REPORTS/"08_execution"/"checksums.json"
HASH08="73ca987cc69a5aa76064a9ffb7f5eaac3d494cf350f46f518ce2e6b223993da0"
COMMIT08="9f57d89dff87a03843c02f7cdf0c01f7c3fb7c69"
WORKERS=2
def read(path):
    return json.loads(path.read_text())

def prior():
    assert __debug__ and sha(P08)==HASH08
    prev=read(P08)
    ex=stress.release_check(stress.contract())
    assert ex["id"]==prev["execution"]
    assert prev["id"]==digest([prev["execution"],prev["files"]])
    assert all(sha(C.REPO_DIR/k)==v for k,v in prev["files"].items())
    return prev["id"]

def design():
    paths=[C.SRC/x for x in ("sensitivity.py","sensitivity_engine.py")]
    spec=dict(commit08=COMMIT08,release08=prior(),release05=read(C.P5_REPORTS/"checksums.json")["id"],
              code={str(p.relative_to(C.REPO_DIR)):sha(p) for p in paths+[PROTOCOL]},
              farms=C.P4_N,sources=list(C.SERVICES),cap=C.MAX_NEW_FLIGHTS,fees=list(C.DISPATCH_FEES),
              seconds_per_solve=C.EXTENDED_SECONDS,draws=C.P3_DRAWS,seed=C.P3_SEED)
    return dict(key=digest(spec),design=spec)

def schedule():
    headers=read(C.P5_REPORTS/"inputs.json")
    assert len(headers)==C.P4_N
    frozen=pd.read_csv(C.P5_REPORTS/"records.csv")
    frame=frozen[frozen.method.isin(["a","c"]) & frozen.cause.eq("service")].copy()
    assert len(frame)==C.P4_N*len(C.SERVICES)*2 and not frame.start_failed.any()
    assert not frame.duplicated(["farm","source","method"]).any()
    supplement=pd.read_csv(C.REPORTS/"06_confirmation"/"supplementary_binary.csv").set_index("uid")
    events={}
    for r in frame.itertuples():
        assert headers[r.farm]["input"]==r.input
        kind={"two flights insufficient":"beyond_two","empty panel":"impossible"}
        status="optimal" if r.solved else kind[r.refusal_reason]
        late=False
        if r.solved and not r.proved:
            z=supplement.loc[r.uid]
            assert z.later_status=="optimal" and z.later_gap==0
            assert (z.later_flights,z.later_candidate100)==(r.flights,r.cost100)
            late=True
        else:
            assert r.proved
        events[r.farm,r.source,r.method]=dict(uid=r.uid,status=status,late_price=late,
            flights=int(r.flights) if r.solved else None,cost100=int(r.cost100) if r.solved else None)
    tasks=[]
    for i,h in enumerate(headers):
        assert h["spec"]["farm"]==i and h["paid"] and not h["missing"]
        tasks.append((h,{s:{p:events[i,s,p] for p in ("a","c")} for s in C.SERVICES}))
    return tasks

def capped(r):
    if r["flights"] is not None and r["flights"]>C.MAX_NEW_FLIGHTS:
        return "beyond_two",None,None
    return r["status"],r["flights"],r["cost100"]

def validate(block,task):
    h,refs=task
    assert block["spec"]==h["spec"] and block["input"]==h["input"] and block["paid"]==h["paid"]
    assert list(block["events"])==list(C.SERVICES)
    for s,event in block["events"].items():
        assert event["affected"]==h["sources"][s]["affected"]
        assert event["original"]==refs[s]
        for p in ("a","c","repeat"):
            r=event[p]
            assert r["cap"]==(C.MAX_NEW_FLIGHTS if p=="repeat" else None)
            assert r["status"] in ("optimal","beyond_two","impossible")
            assert bool(r["empty"])==(r["status"]=="impossible")
            if r["status"]=="optimal":
                assert r["flights"]==len(r["trips"])==r["count_proof"]["value"]
                assert r["cost100"]==r["price_proof"]["value"] and r["jobs"]==r["price_proof"]["jobs"]
                assert set(r["trips"])<=set(r["jobs"])
                assert p!="repeat" or r["flights"]<=C.MAX_NEW_FLIGHTS
            else:
                assert r["flights"] is None and r["cost100"] is None and not r["jobs"]
                if r["status"]=="beyond_two":
                    assert p=="repeat" and r["count_proof"]["value"]>C.MAX_NEW_FLIGHTS
            for proof in (r["count_proof"],r["price_proof"]):
                if proof is not None:
                    assert proof["gap"]<=1e-9 and abs(proof["bound"]-proof["value"])<1e-4
            if p!="repeat":
                old=refs[s][p]
                assert capped(r)==(old["status"],old["flights"],old["cost100"]),(h["spec"]["farm"],s,p,capped(r),old)
        def rank(r,cap=False):
            if r["flights"] is None or (cap and r["flights"]>C.MAX_NEW_FLIGHTS):
                return float("inf"),float("inf")
            return r["flights"],r["cost100"]
        a,c,t=event["a"],event["c"],event["repeat"]
        assert rank(a)<=rank(c)
        assert rank(a,True)<=rank(t,True)<=rank(c,True)
        assert event["copies_used"]==[j for j in t["trips"] if str(j) in block["copies"]]
        if rank(t,True)<rank(c,True):
            assert event["copies_used"]
    return True

def calculate(task):
    h,refs=task
    spec=h["spec"]
    sc,paid,missing=scene_for(spec)
    assert not missing and hex(paid)==h["paid"] and inputs(sc,paid)==h["input"]
    alt,orig=model.expanded(sc,paid)
    block=dict(spec=spec,input=h["input"],paid=hex(paid),repeat_input=inputs(alt,paid),
               copies={str(k):v for k,v in orig.items()},events={})
    for s in C.SERVICES:
        context=loss_context(sc,paid,s)
        assert context==h["sources"][s]
        f=LOSSES.index(s)
        a=model.solve(sc,paid,f,"a")
        c=model.solve(sc,paid,f,"c")
        t=model.solve(alt,paid,f,"c",cap=C.MAX_NEW_FLIGHTS)
        witness=model.check_repeat(alt,paid,f,t)
        block["events"][s]=dict(affected=context["affected"],original=refs[s],a=a,c=c,
                    repeat=t,repeat_check=witness,copies_used=[j for j in t["trips"] if j in orig])
    assert validate(block,task)
    return block

def checkpoint_path(key,i):
    return DATA/key/f"farm_{i:03d}.json"

def load(key,task):
    i=task[0]["spec"]["farm"]
    rec=read(checkpoint_path(key,i))
    assert rec["key"]==key and rec["sha"]==digest([key,rec["block"]])
    validate(rec["block"],task)
    return rec["block"]

def run_one(key,task):
    i=task[0]["spec"]["farm"]
    t=time.perf_counter()
    block=calculate(task)
    block["seconds"]=time.perf_counter()-t
    block["runtime"]=dict(python=platform.python_version(),scipy=scipy.__version__,numpy=np.__version__)
    p=checkpoint_path(key,i)
    assert not p.exists()
    save_text(p,encode(dict(key=key,block=block,sha=digest([key,block])))+"\n")
    load(key,task)
    return i

def run():
    record=design()
    key=record["key"]
    tasks=schedule()
    write_once(DATA/key/"design.json",encode(record)+"\n")
    pending=[]
    for i,task in enumerate(tasks):
        if checkpoint_path(key,i).is_file():
            load(key,task)
        else:
            pending.append(task)
    done=len(tasks)-len(pending)
    print("Checked",done,"stored farms.",len(pending),"remaining.",flush=True)
    if pending:
        workers=max(1,min(WORKERS,os.cpu_count() or 1))
        with ProcessPoolExecutor(max_workers=workers,mp_context=mp.get_context("spawn")) as pool:
            futures={pool.submit(run_one,key,t):t[0]["spec"]["farm"] for t in pending}
            for future in as_completed(futures):
                i=futures[future]
                try:
                    assert future.result()==i
                except Exception:
                    for job in futures:
                        job.cancel()
                    print("Stopped at farm",i,"with previous checked farms preserved.",flush=True)
                    raise
                done+=1
                if done%10==0 or done==len(tasks):
                    print("Verified",done,"of",len(tasks),"farms",flush=True)
    assert design()==record

if __name__=="__main__":
    run()
