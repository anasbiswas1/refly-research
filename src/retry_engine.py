"""Single-threaded Linux coordinator. Exactly one killable solver at a time."""
import os, sys, json, hashlib, platform, time, multiprocessing as mp, traceback
from datetime import datetime, timezone
from pathlib import Path
import config as C
if __name__=="__main__":
    for k in C.P3_THREADS: os.environ[k]="1"
import numpy as np
import scipy
from agent import digest, save_text
from repair import mask
from scene import LOSSES,seed_of
from pilot_scene import validated,verify_plan
from pilot_methods import nominal_greedy,compile_scene
from retry_methods import search
from config import P3_LAYOUTS, CFG
from itertools import product


def design():
    strata=list(product(P3_LAYOUTS,CFG["retention"],CFG["concentration"]))
    methods=list(C.P3_METHODS)
    np.random.default_rng(seed_of(C.NS_TIMING_RETRY,"order")).shuffle(methods)
    event=0
    for st,(size,ret,conc) in enumerate(strata):
        for rep in range(C.P3_PER):
            farm=st*C.P3_PER+rep
            seeds={k:seed_of(C.NS_TIMING_RETRY,st,rep,k) for k in C.P3_STREAMS}
            spec=dict(farm=farm,stratum=st,rep=rep,size=size,retention=ret,assignment=conc,seeds=seeds)
            sources=C.SERVICES+(C.CAMERAS if rep==0 else ())
            runs=[]
            for source in sources:
                offset=event%len(methods)
                order=methods[offset:]+methods[:offset]
                event+=1
                tasks=[(m,0) for m in order]
                if source==C.SERVICES[0]:
                    tasks += [(m,1) for m in reversed(order) if m in C.P3_REPEATS]
                for j,(method,repeat) in enumerate(tasks):
                    runs.append(dict(farm=farm,stratum=st,size=size,source=source,method=method,
                        repeat=repeat,position=j,uid=f"{farm:02d}_{source}_{method}_{repeat}"))
            yield dict(spec=spec,runs=runs)



def stamp():
    return datetime.now(timezone.utc).isoformat()

def identity():
    cpu=next((l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")),platform.machine())
    return dict(cpu=cpu,python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                platform=platform.machine(),threads=1,gap=0,limit=C.P3_LIMIT,integrality=C.P3_TOL)
def memory():
    return next((int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable")),None)
def filehash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def contract():
    assert C.NS_TIMING_RETRY not in {C.NS_TIMING_V3, C.NS_TEST_V3, C.NS_STRESS_V3, C.P3_WARM}
    mods={k:filehash(C.SRC/(k+".py")) for k in C.P3B_MODULES}
    plan=list(design())
    tasks=[x for farm in plan for x in farm["runs"]]
    assert len(tasks)==len(set(t["uid"] for t in tasks))==992
    return dict(namespace=C.NS_TIMING_RETRY,modules=mods,deadlines=C.P3_DEADLINES,farms=plan)

def child(conn,sc,paid,f,method):
    try:
        conn.send(("ready",0,None))
        conn.recv()
        start=time.perf_counter()
        def send(kind,value):
            conn.send((kind,time.perf_counter()-start,value))
        search(sc,paid,f,method,send)
        send("end",None)
    except BaseException:
        conn.send(("error",0,traceback.format_exc()))
    finally:
        conn.close()

def timed(sc,paid,f,method,limit=C.P3_LIMIT):
    ctx=mp.get_context("fork")
    rx,tx=ctx.Pipe()
    proc=ctx.Process(target=child,args=(tx,sc,paid,f,method))
    proc.start(); tx.close()
    trace=[]; elapsed=limit; timed_out=True
    try:
        if not rx.poll(C.P3_LIMIT) or rx.recv()[0]!="ready": raise RuntimeError("Worker failed to start")
        end=time.perf_counter()+limit
        rx.send(True)
        while rx.poll(max(0,end-time.perf_counter())):
            kind,s,value=rx.recv()
            if kind=="error":raise RuntimeError(value)
            if s>limit:break
            if kind=="end":
                elapsed=s;timed_out=False;break
            trace.append(dict(kind=kind,t=s,value=value))
    finally:
        if proc.is_alive(): proc.kill()
        proc.join();rx.close()
    return dict(trace=trace,elapsed=elapsed,timeout=timed_out)

def inputs(sc,paid):
    h=hashlib.sha256()
    for k in ("vis","pos","centre","normal","check_vis","rotation"):
        h.update(sc[k].tobytes())
    h.update(str(paid).encode())
    h.update(repr(sc['jobs']).encode())
    h.update(repr(sc["products"]).encode())
    for r in sc["raws"]:
        h.update(repr((r["uid"],r["cam"],r["trip"],r["retained"],r["svc0"])).encode())
        h.update(r["fwd"].tobytes())
    return h.hexdigest()

def check_group(rows):
    exact={}
    for r in rows:
        if r["start_failed"]: continue
        proof=next((x["value"] for x in r['trace'] if x['kind']=='proof'),None)
        vals=[e["value"] for e in r["trace"] if e["kind"]=="valid"]
        if not proof:continue
        if proof["result"]=="refused":
            assert not vals
            value=(float("inf"),float("inf"))
        else:
            value=vals[-1]["flights"],vals[-1]["cost100"]
            assert proof["cost100"]==value[1]
        m=r["method"]
        if m in ("scan","binary"):m="a"
        if m in exact and value!=exact[m]: raise ValueError(("Reference disagreement",r["uid"],exact[m],value))
        exact[m]=value
    for a,b in (("a","b"),("b","c"),("a","c")):
        if a in exact and b in exact: assert exact[a]<=exact[b],(a,b,rows[0]["uid"])
    if "a" in exact:
        for r in rows:
            for x in r['trace']:
                if x['kind']=='valid':
                    assert exact['a']<=(x['value']['flights'],x['value']['cost100']),r['uid']

def read(path):
    obj=json.loads(path.read_text())
    assert digest(obj["row"])==obj["sha256"],path
    return obj["row"]

def warm():
    spec=dict(size=C.DEV_SIZE,assignment="balanced",retention=C.CFG["retention"][0],
              seeds={k:seed_of(C.P3_WARM,C.DEV_SIZE,k) for k in C.P3_STREAMS})
    sc=validated(spec)
    paid=mask(np.flatnonzero(nominal_greedy(compile_scene(sc,[0]))))
    for m in C.P3_METHODS:
        timed(sc,paid,LOSSES.index(C.SERVICES[0]),m)

def main():
    manifest=contract()
    key=digest(manifest)
    store=C.P3B_DATA/key
    save_text(store/"manifest.json",json.dumps(manifest,indent=1))
    rt=identity()
    host=digest([platform.node(),Path("/proc/sys/kernel/random/boot_id").read_text().strip() if Path("/proc/sys/kernel/random/boot_id").exists() else platform.node()])
    session=str(time.time_ns())
    paths=[]; notes=[]; warmed=False
    for entry in manifest['farms']:
        spec=entry["spec"]; farm=spec["farm"]
        block=store/f"farm_{farm:02d}"
        meta=block/"header.json"
        def filename(t):return block/(t["uid"]+".json")
        header=json.loads(meta.read_text()) if meta.exists() else {}
        complete=all(filename(t).exists() for t in entry["runs"])
        if header and (rt!=header["runtime"] or (not complete and host!=header["host"])):
            reason="runtime changed" if rt!=header["runtime"] else "host changed in unfinished farm"
            moved=store/("previous_"+session+"_"+block.name)
            block.rename(moved)
            save_text(moved/"restart.json",json.dumps(dict(reason=reason,when=stamp())))
            notes.append([farm,reason]);header={};complete=False
        if not complete:
            if not warmed:warm();warmed=True
            sc=validated(spec)
            P=compile_scene(sc,[0])
            paid=None if P["n_infeasible"] else mask(np.flatnonzero(nominal_greedy(P)))
            sig=inputs(sc,paid)
            if header:assert header["input"]==sig
            else:
                header=dict(input=sig,runtime=rt,host=host,when=stamp(),free_kib=memory(),
                            missing=sorted(P["impossible"]),paid=str(paid),spec=spec)
                save_text(meta,json.dumps(header))
        farm_rows=[];cached=0
        for task in entry['runs']:
            path=filename(task)
            if path.exists():
                record=read(path)
                assert all(record[k]==v for k,v in task.items())
                assert record["input"]==header["input"] and record["contract"]==key
                cached+=1
            else:
                assert inputs(sc,paid)==sig
                result=dict(trace=[],elapsed=None,timeout=False) if paid is None else timed(sc,paid,LOSSES.index(task["source"]),task["method"])
                record=dict(**task,**result,contract=key,input=sig,start_failed=paid is None,
                            when=stamp(),session=session,host=host,free_kib=memory())
                save_text(path,json.dumps(dict(row=record,sha256=digest(record)),allow_nan=False))
            farm_rows.append(record)
            paths.append(str(path.relative_to(store)))
        for src in set(r["source"] for r in farm_rows):
            check_group([r for r in farm_rows if r["source"]==src])
        print(f"Farm {farm+1}/{len(manifest['farms'])} | {len(paths)} records | {cached} reused here | {sum(r['timeout'] for r in farm_rows)} timeouts",flush=True)
    save_text(store/"index.json",json.dumps(dict(paths=paths,runtime=rt,session=session,restarts=notes)))
    print("Timing complete",key,flush=True)

if __name__=="__main__":
    main()
