"""Resume optional uncapped calculations without invalidating the main comparison."""
from itertools import groupby
import json
import pandas as pd
import config as C
from agent import checkpoint, fingerprint, lost_jobs
from baselines import paid_state, blocked_for, verify_extra, check_event
from compile import compile_scene
from repair import mask, bits, RepairIndex
from scene import LOSSES
from milp import direct_milp
from summaries import paired

def pending(row):
    return (row["policy"] != "d" and row["status"]=="more than two required"
            and row["extended_kind"] in ("limit","unresolved"))

class StillOpen(Exception):
    pass

def retry(records):
    key = fingerprint(("baselines","extension_retry"))
    reference = {(r["farm"],r["source"]):r for r in json.loads(C.V2_RECORDS.read_text())["milp"]}
    work = [r for r in records if pending(r)]
    print("Unresolved uncapped prices before retry",len(work))
    for farm, rows in groupby(work, key=lambda r:r["farm"]):
        sc, paid, shared = paid_state(farm)
        for r in rows:
            p, source = r["policy"],r["source"]
            f = LOSSES.index(source)
            L = lost_jobs(sc,f)
            K, B = paid & ~L, blocked_for(sc,paid,L,p)
            I = RepairIndex(compile_scene(sc,[f]))
            assert r["shared"]==shared and list(bits(K))==r["kept_jobs"]
            name = f"uncapped_{farm}_{f}_{p}"
            print(name, r["extended_kind"], "retry or load verified answer",flush=True)
            def solve():
                z=direct_milp(sc,f,K,B,seconds=C.CFG["milp_seconds"],
                              flight_limit=(I.trips & ~(K|B)).bit_count())
                if z["mip_status"] in ("limit","unresolved"):
                    raise StillOpen(z["mip_status"])
                return z
            def verify(z):
                assert z["mip_status"]=="optimal", (name,z)
                alt=verify_extra(I,K,B,mask(z["mip_jobs"]),p,paid)
                assert alt["flights"]==z["mip_trips"]>C.MAX_NEW_FLIGHTS
                assert alt["cost100"]==z["mip_cost"]
            r["extended_initial_status"]=r["extended_kind"]
            try:
                z, hit=checkpoint(C.BASE_CACHE,key,name,solve,verify)
            except StillOpen as exc:
                r["extended_kind"]=str(exc)
                print(name,"still unresolved. No inferred price or flight count.")
                continue
            r.update(extended_flights=z["mip_trips"], extended_cost100=z["mip_cost"],
                     extended_kind="optimal",extended_jobs=z["mip_jobs"])
            print(name,"resumed" if hit else "solved",z["mip_trips"],"flights")
            group=[v for v in records if (v["farm"],v["source"])==(farm,source)]
            check_event(group,farm,f,paid,reference[farm,source])
    assert all(pending(r) or r["extended_kind"]=="optimal" for r in work)

def reconcile(tables,records):
    ext=tables["extended_savings"]
    ext["unresolved_events"]=0
    for idx,row in ext.iterrows():
        if row.comparator=="repeat":
            continue
        events={}
        for r in records:
            if r["cause"]==row.cause:
                events.setdefault((r["farm"],r["source"]),{})[r["policy"]]=r
        complete=[e for e in events.values() if not any(pending(e[p]) for p in [row.policy,row.comparator])]
        for k,v in paired(complete,row.policy,row.comparator,True).items():
            if k!="events":
                ext.at[idx,k]=v
        ext.at[idx,"unresolved_events"]=len(events)-len(complete)
    print("Unresolved uncapped cases",[(r["farm"],r["source"],r["policy"]) for r in records if pending(r)])
    return tables
