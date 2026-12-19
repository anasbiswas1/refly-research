"""Run the predeclared comparison. All planning and estimation code is frozen."""
import config as C
import os
if __name__ == "__main__":
    for k in C.P3_THREADS:
        os.environ[k] = "1"

import sys
import json
import time
import platform
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
from agent import digest, save_text, lost_jobs
from baselines import blocked_for
from repair import mask
from scene import LOSSES, seed_of
from pilot_scene import validated, verify_plan
from pilot_methods import compile_scene, nominal_greedy
import retry_engine as E
from retry_report import at
import study_freeze as freeze
import confirmation_report as report


def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)


def verify_design(expected):
    lock = freeze.verify()
    assert lock["id"] == expected, "The committed freeze differs from the expected one."
    rec = lock["record"]
    assert rec["status"] == "DESIGN_FROZEN" and rec["test"] == C.NS_TEST_V3
    assert rec["test"] not in [rec["stress"], *rec["excluded_namespaces"]]
    order = pd.read_csv(C.P4_ORDER)
    assert len(order) == rec["calls"]
    assert len(order.farm.unique()) == rec["farms"]
    return rec,order


def plan_for(order, namespace):
    # The production entry point supplies only the namespace from the verified lock.
    tasks = order.to_dict("records")
    farms = []
    for i,g in order.groupby("farm",sort=False):
        head = g.iloc[0]
        st,rep = int(head.stratum),int(head.rep)
        spec = dict(farm=int(i),stratum=st,rep=rep,size=int(head["size"]),
                    retention=float(head.retention),assignment=str(head.assignment),
                    seeds={k:seed_of(namespace,st,rep,k) for k in C.P3_STREAMS})
        assert (spec["size"],spec["retention"],spec["assignment"]) == C.P4_STRATA[st]
        assert list(g.source.unique()) == list(C.P4_SOURCES)
        batch = [tasks[j] for j in g.index]
        farms.append(dict(spec=spec,runs=batch))
    seeds = [s for e in farms for s in e["spec"]["seeds"].values()]
    assert len(seeds)==len(set(seeds))==C.P4_N*len(C.P3_STREAMS)
    return farms


def contract(expected):
    rec,order = verify_design(expected)
    inputs = [C.P5_ENGINE,Path(report.__file__),C.TESTS/C.P5_TEST]
    body = dict(freeze=expected,order_sha256=freeze.sha(C.P4_ORDER),namespace=rec["test"],
                seconds=rec["deadline_s"],calls=rec["calls"],methods=rec["methods"],
                code={p.name:freeze.sha(p) for p in inputs},farms=plan_for(order,rec["test"]))
    return dict(key=digest(body),plan=body),order


def write_once(path,body):
    if path.exists():
        assert path.read_bytes() == body.encode("utf-8"), f"Different existing record at {path}"
    else:
        save_text(path,body)


def checkpoint(path,block):
    # A short rolling farm file keeps the number of Drive files bounded.
    save_text(path,encode(dict(sha256=digest(block),block=block)))


def restore(path,key,entry):
    saved = json.loads(path.read_text())
    block = saved["block"]
    assert digest(block) == saved["sha256"], f"Checksum mismatch at {path}"
    assert block["key"] == key and block["spec"] == entry["spec"]
    rows = block["rows"]
    assert len(rows) <= len(entry["runs"])
    for task,row in zip(entry["runs"],rows):
        assert all(row[k]==v for k,v in task.items()),task["uid"]
        assert row["input"] == block["input"] and row["host"] == block["host"]
        assert row["start_failed"] == bool(block["missing"])
        check_trace(row)
    return block


def scene_for(spec):
    scene = validated(spec)
    nominal = compile_scene(scene,[0])
    missing = sorted(map(int,nominal["impossible"]))
    assert bool(missing) == bool(nominal["n_infeasible"])
    paid = None
    if not missing:
        paid = mask(np.flatnonzero(nominal_greedy(nominal)))
        assert verify_plan(scene,0,paid)
    return scene,paid,missing


def loss_context(sc,paid,source):
    # These values are kept for reporting. A timed worker always rebuilds them.
    f = LOSSES.index(source)
    loss = lost_jobs(sc,f)
    surviving = paid & ~loss
    blocks = {k:hex(blocked_for(sc,paid,loss,k)) for k in C.POLICIES}
    return dict(loss=hex(loss),kept=hex(surviving),blocked=blocks,
                affected=not bool(verify_plan(sc,f,surviving)))


def new_block(entry,key,runtime,host,sc,paid,missing):
    return dict(spec=entry["spec"],key=key,host=host,runtime=runtime,
                input=E.inputs(sc,paid),paid=hex(paid) if paid is not None else None,
                missing=missing,created=E.stamp(),rows=[],
                sources={} if paid is None else
                {src:loss_context(sc,paid,src) for src in C.P4_SOURCES})


def check_trace(row):
    seq = row["trace"]
    if row["start_failed"]:
        assert row["elapsed"] is None and not seq and not row["timeout"]
        return
    assert 0 <= row["elapsed"] <= C.P4_SECONDS
    if row["timeout"]:
        assert row["elapsed"] == C.P4_SECONDS
    times = [x["t"] for x in seq]
    assert times==sorted(times) and all(0<=t<=row["elapsed"] for t in times)
    assert all(x["kind"] in {"valid","minimum","proof","bound","solver","conflict"} for x in seq)
    proof = [x for x in seq if x["kind"]=="proof"]
    assert len(proof)<=1
    vals = [x["value"] for x in seq if x["kind"]=="valid"]
    minima = [x["value"] for x in seq if x["kind"]=="minimum"]
    assert len(minima)<=1 and all(0<=v<=C.MAX_NEW_FLIGHTS for v in minima)
    if vals and minima:
        assert vals[-1]["flights"]==minima[0]
    if proof:
        assert proof[0]==seq[-1]
        cert = proof[0]["value"]
        if cert["result"]=="refused":
            assert not vals and not minima and cert.get("reason")
        else:
            assert cert["result"]=="optimal" and vals and minima
            assert vals[-1]["cost100"] == cert["cost100"]
    previous = None
    for x in vals:
        score = (x["flights"],x["cost100"],x["jobs"])
        assert previous is None or score < previous
        previous = score
    if not row["timeout"] and row["method"] in ("a","b","c","scan"):
        assert proof, row["uid"]


def check_plan(sc,paid,context,row):
    check_trace(row)
    if paid is None:
        assert row["start_failed"]
        return
    f = LOSSES.index(row["source"])
    policy = row["method"] if row["method"] in C.POLICIES else "a"
    banned = int(context["blocked"][policy],16)
    keep = int(context["kept"],16)
    assert keep == paid & ~int(context["loss"],16)
    for event in row["trace"]:
        if event["kind"] != "valid":
            continue
        v = event["value"]
        jobs = v["jobs"]
        assert jobs == sorted(set(jobs)) and all(0<=j<len(sc["jobs"]) for j in jobs)
        extra = mask(jobs)
        assert not extra & (paid|banned)
        assert v["cost100"] == sum(sc["jobs"][j]["cost"] for j in jobs)
        assert v["flights"] == sum(sc["jobs"][j]["kind"]=="trip" for j in jobs)
        assert 0<=v["flights"]<=C.MAX_NEW_FLIGHTS
        assert verify_plan(sc,f,keep|extra)


def snapshot(row,header):
    data = at(row,C.P4_SECONDS)
    events = row["trace"]
    def last(kind):
        return next((x["value"] for x in reversed(events) if x["kind"]==kind),{})
    valid,proof,solver,bound = (last(k) for k in ("valid","proof","solver","bound"))
    data["affected"] = header["sources"].get(row["source"],{}).get("affected")
    reason = proof.get("reason")
    if reason=="binary infeasible":
        reason = "empty panel" if solver.get("mip_reason")=="empty geometric row" else "two flights insufficient"
    data["refusal_reason"] = reason
    data["solver_status"] = solver.get("mip_status")
    data["solver_gap"] = solver.get("mip_gap")
    data["solver_weighted_dual"] = solver.get("mip_dual_bound")
    # A binary dual can include a flight weight. Never treat that as a price.
    data["lower100"] = data["cost100"] if data["status"]=="optimal" else bound.get("lower100")
    data["upper100"] = valid.get("cost100")
    if data["lower100"] is not None and data["upper100"] is not None:
        assert data["lower100"] <= data["upper100"]
    data["price_gap100"] = (None if data["lower100"] is None or data["upper100"] is None
                            else data["upper100"]-data["lower100"])
    data["verified_jobs"] = encode(valid["jobs"]) if valid else None
    data["trace_hash"] = digest(row)
    return data


def host_id():
    p = Path("/proc/sys/kernel/random/boot_id")
    return digest([platform.node(),p.read_text().strip() if p.exists() else platform.node()])


def finish_block(block,entry):
    assert len(block["rows"])==len(entry["runs"])
    group = defaultdict(list)
    for task,row in zip(entry["runs"],block["rows"]):
        assert all(row[k]==v for k,v in task.items())
        group[row["source"]].append(row)
    assert set(group) == set(C.P4_SOURCES)
    for g in group.values():
        E.check_group(g)


def run_farm(entry,key,store,runtime,host,session,warm):
    spec = entry["spec"]
    path = store/f"farm_{spec['farm']:03d}.json"
    block = restore(path,key,entry) if path.exists() else None
    if block:
        complete = len(block["rows"])==len(entry["runs"])
        if block["runtime"]!=runtime or (not complete and block["host"]!=host):
            dest = store/"previous"/session/path.name
            dest.parent.mkdir(parents=True,exist_ok=True)
            path.rename(dest)
            print("Preserved prior block after a runtime or partial host change",dest.name,flush=True)
            block = None
        elif complete:
            finish_block(block,entry)
            return block,len(block["rows"])
    if not warm[0]:
        E.warm()
        warm[0] = True
    sc,paid,missing = scene_for(spec)
    fresh = new_block(entry,key,runtime,host,sc,paid,missing)
    if block is None:
        block = fresh
    else:
        for k in ("input","paid","missing","sources","spec"):
            assert fresh[k]==block[k],(path,k)
        for row in block["rows"]:
            check_plan(sc,paid,block["sources"].get(row["source"]),row)
    reused = len(block["rows"])
    for task in entry["runs"][reused:]:
        f = LOSSES.index(task["source"])
        assert E.inputs(sc,paid)==block["input"]
        result = (dict(trace=[],elapsed=None,timeout=False) if paid is None else
                  E.timed(sc,paid,f,task["method"],limit=C.P4_SECONDS))
        row = dict(**task,**result,host=host,session=session,when=E.stamp(),
                   start_failed=paid is None,input=block["input"],free_kib=E.memory())
        try:
            check_plan(sc,paid,block["sources"].get(task["source"]),row)
        except Exception:
            checkpoint(store/"conflicts"/(task["uid"]+"_"+session+".json"),dict(row=row,header=block))
            raise
        block["rows"].append(row)
        checkpoint(path,block)
    finish_block(block,entry)
    return block,reused


def validate_publication(manifest):
    p = C.P5_REPORTS
    info = json.loads((p/"checksums.json").read_text())
    assert info["contract"] == manifest["key"]
    assert info["id"] == digest([info["contract"],info["files"]])
    for name,signature in info["files"].items():
        assert Path(name).name == name and freeze.sha(p/name)==signature,name
    assert {"manifest.json","summary.md","results.json","records.csv","traces.jsonl",
            "inputs.json","estimates.csv","contrasts.csv"} <= set(info["files"])
    assert json.loads((p/"manifest.json").read_text()) == manifest
    return info


def publish(manifest,order,blocks):
    p = C.P5_REPORTS
    rows = [snapshot(r,b) for b in blocks for r in b["rows"]]
    records = pd.DataFrame(rows)
    assert records.uid.tolist()==order.uid.tolist()
    tables,claims,body = report.summarize(records,order)
    tables["records"] = records
    headers = [{k:v for k,v in block.items() if k!="rows"} for block in blocks]
    info = dict(contract=manifest["key"],freeze=manifest["plan"]["freeze"],
                calls=len(rows),invalid_farms=sum(bool(b["missing"]) for b in blocks),
                timeouts=int(records.timeout.sum()),claims=claims,
                sessions=int(records.session.nunique()),hosts=int(records.host.nunique()),
                started_utc=min(records.when),last_record_utc=max(records.when),
                charged_worker_seconds=float(records.capped_s.sum()))
    texts = {name+".csv":df.to_csv(index=False,lineterminator="\n") for name,df in tables.items()}
    texts["inputs.json"] = encode(headers)+"\n"
    texts["traces.jsonl"] = "".join(encode(r)+"\n" for b in blocks for r in b["rows"])
    texts["results.json"] = json.dumps(info,indent=2,allow_nan=False)+"\n"
    texts["summary.md"] = body+"\n## Measurement record\n\n"+(
        f"Freeze `{info['freeze']}`. {info['calls']:,} scheduled measurements across {info['sessions']} session(s). "
        f"There were {info['invalid_farms']} failed nominal starts and {info['timeouts']} hard timeouts. "
        "A timeout can retain a verified plan. See records.csv for the evidence at two seconds. "
        "The input file records paid and blocked masks in hexadecimal. Each line of traces.jsonl contains one timed call or a failed-start placeholder in the locked order. "
        "A binary dual bound includes the flight weight and is reported separately.\n")
    files = {"manifest.json":freeze.sha(C.P5_MANIFEST)}
    for name,text in sorted(texts.items()):
        write_once(p/name,text)
        files[name] = freeze.sha(p/name)
    index = dict(contract=manifest["key"],files=files,id=digest([manifest["key"],files]))
    write_once(p/"checksums.json",json.dumps(index,indent=2)+"\n")
    return validate_publication(manifest)


def main(expected):
    assert __debug__ and all(os.environ.get(k)=="1" for k in C.P3_THREADS)
    manifest,order = contract(expected)
    key = manifest["key"]
    write_once(C.P5_MANIFEST,encode(manifest)+"\n")
    if (C.P5_REPORTS/"checksums.json").exists():
        print("Verified saved report",validate_publication(manifest)["id"])
        return
    runtime = dict(**E.identity(), external_seconds=C.P4_SECONDS, pandas=pd.__version__)
    session,host = str(time.time_ns()),host_id()
    store = C.P5_DATA/key
    store.mkdir(parents=True,exist_ok=True)
    warm = [False]
    start = time.perf_counter()
    farms = manifest["plan"]["farms"]
    blocks = []
    reused = 0
    for entry in farms:
        try:
            block,count = run_farm(entry,key,store,runtime,host,session,warm)
        except Exception as error:
            save_text(store/"conflicts"/(session+".json"),encode(dict(farm=entry["spec"]["farm"],
                when=E.stamp(),reason=str(error),error=type(error).__name__)))
            raise
        reused += count
        blocks.append(block)
        print(f"Farm {len(blocks)}/{len(farms)} | {sum(len(b['rows']) for b in blocks):,} records | "
              f"{reused:,} reused | {(time.perf_counter()-start)/60:.1f} min",flush=True)
    # Verify the stored bytes again before using them for inference.
    for entry,block in zip(farms,blocks):
        path = store/f"farm_{entry['spec']['farm']:03d}.json"
        assert digest(restore(path,key,entry))==digest(block)
    assert contract(expected)[0]["key"] == key
    result = publish(manifest,order,blocks)
    print("Complete. Verified result",result["id"],flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
