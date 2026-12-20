"""Notebook 13 engine. Refusal groups on the planning and scale withdrawals, and timed two-flight calls."""
import os
import config as C
if __name__ == "__main__":
    for name in C.P3_THREADS:
        os.environ[name] = "1"
import json
import time
import hashlib
import traceback
import multiprocessing as mp
from pathlib import Path
import numpy as np
import pandas as pd
import scale_study as Z
import retry_methods as RM
import refusal_groups as G
from scene import LOSSES, seed_of
from agent import digest, save_text, lost_jobs
from baselines import blocked_for

STAGE = "13_refusal_groups"
REPORTS, DATA, FIGURES = C.REPORTS / STAGE, C.DATA / STAGE, C.FIGURES / STAGE
PROTOCOL = C.DOCS / "refusal_groups_13.md"
CODE = ("refusal_groups", "refusal_study", "retry_methods", "pilot_methods", "repair", "compile",
        "scale_study", "pilot_scene", "scene", "baselines", "agent", "config")
METHODS = ("a", "scan")
LIMIT, READ = Z.LIMIT, Z.READ
BUDGET = C.MAX_NEW_FLIGHTS
SCALE = C.REPORTS / "11_scale"
INPUTS = ("05_confirmation", "09_sensitivity", "11_scale")
KINDS = {"valid", "minimum", "proof", "bound", "conflict", "certificate"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def stamp():
    return Z.stamp()


def check_inputs():
    """The committed releases this notebook reads must be unchanged. Returns their release ids."""
    ids = {}
    for stage in INPUTS:
        idx = json.loads((C.REPORTS / stage / "checksums.json").read_text())
        for rel, h in idx["files"].items():
            path = C.REPO_DIR / rel if (C.REPO_DIR / rel).exists() else C.REPORTS / stage / rel
            assert sha(path) == h, f"{rel} changed since notebook {stage[:2]}"
        ids[stage] = idx.get("id") or digest(idx["files"])
    return ids


def contract():
    manifest11 = json.loads((SCALE / "manifest.json").read_text())
    body = dict(stage=STAGE, protocol=sha(PROTOCOL), code={m: sha(C.SRC / (m + ".py")) for m in CODE},
                scale_key=manifest11["key"], inputs=check_inputs(), order=sha(C.P4_ORDER),
                methods=list(METHODS), limit=LIMIT, read=list(READ), budget=BUDGET,
                scale_farms=len(Z.design()))
    return dict(key=digest(body), plan=body)


def expected_cpu():
    """The processor model that timed notebook 11. Times are compared only on the same model."""
    key = json.loads((SCALE / "manifest.json").read_text())["key"]
    first = Z.DATA / key / "farm_000.json"
    assert first.exists(), f"The notebook 11 run store is missing at {first}"
    return json.loads(first.read_text())["block"]["runtime"]["cpu"]


# ----------------------------------------------------------------------------- census
def census(sc, paid, f):
    """Group, check and times for one withdrawal under REFLY's permissions. Untimed context."""
    loss = lost_jobs(sc, f)
    K, B = paid & ~loss, blocked_for(sc, paid, loss, "a")
    trips = {t["job"] for t in sc["trips"]}
    t0 = time.perf_counter()
    P = RM.compile_remaining(sc, f, K, B)
    t1 = time.perf_counter()
    if P["n_infeasible"]:
        missing = sorted(map(int, P["impossible"]))
        ok = G.check_missing(sc, f, K, B, missing)
        t2 = time.perf_counter()
        return dict(missing=missing, needing=None, group=[], checked=bool(ok), compile_s=t1 - t0,
                    find_s=0.0, check_s=t2 - t1)
    items = G.supports(P, trips, K)
    group = G.find_group(items, BUDGET + 1)
    t2 = time.perf_counter()
    ok = G.check_group(sc, f, K, B, group) if group else None
    t3 = time.perf_counter()
    return dict(missing=[], needing=len(items), group=group, checked=ok, compile_s=t1 - t0,
                find_s=t2 - t1, check_s=t3 - t2)


def planning_outcomes():
    """REFLY's two-flight outcome per planning withdrawal and the uncapped count for service losses."""
    pairs = pd.read_csv(C.REPORTS / "05_confirmation" / "pairs.csv")
    a = pairs[pairs.left.eq("a")][["farm", "source", "left_status"]].drop_duplicates()
    assert not a.duplicated(["farm", "source"]).any()
    status = {(int(r.farm), r.source): r.left_status for r in a.itertuples()}
    unl = pd.read_csv(C.REPORTS / "09_sensitivity" / "pairs.csv")
    unl = unl[unl.scenario.eq("unlimited")]
    kstar = {(int(r.farm), r.source): (None if pd.isna(r.a_flights) else int(r.a_flights)) for r in unl.itertuples()}
    return status, kstar


def run_planning(store, key):
    from confirmation_engine import plan_for, scene_for
    path = store / "planning.json"
    rows = []
    if path.exists():
        saved = json.loads(path.read_text())
        assert saved["key"] == key and digest(saved["rows"]) == saved["sha256"]
        rows = saved["rows"]
    status, kstar = planning_outcomes()
    farms = plan_for(pd.read_csv(C.P4_ORDER), C.NS_TEST_V3)
    done = {r["farm"] for r in rows}
    start = time.perf_counter()
    for k, entry in enumerate(farms):
        spec = entry["spec"]
        if spec["farm"] in done:
            continue
        sc, paid, missing = scene_for(spec)
        assert paid is not None and not missing
        for source in LOSSES[1:]:
            f = LOSSES.index(source)
            x = census(sc, paid, f)
            rows.append(dict(study="planning", cause="service" if source in C.SERVICES else "camera",
                             farm=spec["farm"], size=spec["size"], source=source,
                             status=status[(spec["farm"], source)], kstar=kstar.get((spec["farm"], source)), **x))
        save_text(path, encode(dict(key=key, sha256=digest(rows), rows=rows)))
        if (k + 1) % 24 == 0:
            print(f"Planning census {k + 1}/{len(farms)} farms | {(time.perf_counter() - start) / 60:.1f} min",
                  flush=True)
    assert len(rows) == len(farms) * (len(LOSSES) - 1)
    return rows


# ----------------------------------------------------------------------------- timed calls
def child(conn, sc, paid, f, method):
    try:
        conn.send(("ready", 0, None))
        conn.recv()
        start = time.perf_counter()

        def send(kind, value):
            conn.send((kind, time.perf_counter() - start, value))
        G.search(sc, paid, f, method, send)
        send("end", None)
    except BaseException:
        conn.send(("error", 0, traceback.format_exc()))
    finally:
        conn.close()


def timed(sc, paid, f, method, limit=LIMIT):
    """The notebook 11 harness: one killable worker, the clock from the fork, compilation included."""
    ctx = mp.get_context("fork")
    rx, tx = ctx.Pipe()
    proc = ctx.Process(target=child, args=(tx, sc, paid, f, method))
    proc.start()
    tx.close()
    trace, elapsed, timeout, error = [], limit, True, None
    try:
        if not rx.poll(C.P3_LIMIT) or rx.recv()[0] != "ready":
            raise RuntimeError("Worker failed to start")
        end = time.perf_counter() + limit
        rx.send(True)
        while rx.poll(max(0, end - time.perf_counter())):
            kind, s, value = rx.recv()
            if kind == "error":
                elapsed, timeout, error = min(time.perf_counter() - (end - limit), limit), False, value
                break
            if s > limit:
                break
            if kind == "end":
                elapsed, timeout = s, False
                break
            trace.append(dict(kind=kind, t=s, value=value))
    finally:
        if proc.is_alive():
            proc.kill()
        proc.join()
        rx.close()
    return dict(trace=trace, elapsed=elapsed, timeout=timeout, error=error)


def warm():
    spec = dict(size=128, retention=C.CFG["retention"][1], assignment="balanced",
                seeds={k: seed_of(Z.FIXTURE, 128, k) for k in C.P3_STREAMS})
    sc, paid, missing = Z.scene_for(spec)
    assert paid is not None
    for m in METHODS:
        timed(sc, paid, LOSSES.index(C.SERVICES[0]), m)


def old_outcomes():
    """Notebook 11 answers of REFLY and the row scan at 30 seconds, by farm, source and method."""
    r = pd.read_csv(SCALE / "records.csv")
    r = r[r.method.isin(METHODS) & ~r.start_failed]
    out = {}
    for x in r.itertuples():
        st = getattr(x, f"status_{LIMIT}s")
        if st == "optimal":
            val = (int(getattr(x, f"flights_{LIMIT}s")), int(getattr(x, f"cost100_{LIMIT}s")))
        elif st == "refused":
            val = ("refused", x.refusal)
        else:
            val = None
        out[(int(x.farm), x.source, x.method)] = val
    return out


def check_timed(sc, paid, row, old):
    """Recheck one timed call outside the worker. Returns the issues found."""
    issues = []
    if row.get("error"):
        return [f"worker error in {row['uid']}: " + row["error"].strip().splitlines()[-1]]
    assert all(x["kind"] in KINDS for x in row["trace"]), row["uid"]
    plain = dict(row, trace=[x for x in row["trace"] if x["kind"] != "certificate"])
    Z.check_row(sc, paid, plain)
    certs = [x for x in row["trace"] if x["kind"] == "certificate"]
    out = Z.outcome(plain)
    f = LOSSES.index(row["source"])
    loss = lost_jobs(sc, f)
    K, B = paid & ~loss, blocked_for(sc, paid, loss, "a")
    if out is not None and out[0] == "refused":
        if len(certs) != 1 or row["trace"][-2] is not certs[0]:
            issues.append(f"{row['uid']}: a refusal without one certificate just before it")
        else:
            c = certs[0]["value"]
            if c["kind"] == "group" and not (len(c["panels"]) > BUDGET and G.check_group(sc, f, K, B, c["panels"])):
                issues.append(f"{row['uid']}: the group failed the check outside the worker")
            if c["kind"] == "no legal pair" and not G.check_missing(sc, f, K, B, c["panels"]):
                issues.append(f"{row['uid']}: the missing pair failed the check outside the worker")
    elif certs:
        issues.append(f"{row['uid']}: a certificate without a refusal")
    if out is not None and old is not None and out != old:
        issues.append(f"{row['uid']}: answer {out} differs from notebook 11 {old}")
    return issues


def load_block(path, key, spec):
    saved = json.loads(path.read_text())
    block = saved["block"]
    assert digest(block) == saved["sha256"], f"Checksum mismatch at {path}"
    assert block["key"] == key and block["spec"] == spec
    return block


def checkpoint(path, block):
    save_text(path, encode(dict(sha256=digest(block), block=block)))


def run_scale_farm(entry, k, key, store, runtime, host, session, warmed, old):
    spec = entry["spec"]
    path = store / f"farm_{spec['farm']:03d}.json"
    runs = [dict(farm=spec["farm"], size=spec["size"], source=s, method=m, uid=f"{spec['farm']:03d}_{s}_{m}")
            for i, s in enumerate(C.SERVICES)
            for m in (METHODS if (3 * k + i) % 2 == 0 else METHODS[::-1])]
    block = load_block(path, key, spec) if path.exists() else None
    if block:
        complete = block["start_failed"] or len(block["timed"]) == len(runs)
        if block["runtime"]["cpu"] != runtime["cpu"] or (not complete and block["host"] != host):
            dest = store / "previous" / session / path.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            path.rename(dest)
            print("Kept an earlier block aside after a processor or host change:", dest.name, flush=True)
            block = None
        elif complete:
            return block, len(runs)
    if not warmed[0]:
        warm()
        warmed[0] = True
    t0 = time.perf_counter()
    sc, paid, missing = Z.scene_for(spec)
    setup = time.perf_counter() - t0
    if block is None:
        block = dict(spec=spec, key=key, runtime=runtime, host=host, created=stamp(), setup_s=setup,
                     scene=dict(panels=sc["n"], trips=len(sc["trips"]), jobs=len(sc["jobs"])),
                     start_failed=paid is None, census=[], timed=[], issues=[])
        if paid is not None:
            for source in C.SERVICES:
                block["census"].append(dict(source=source, **census(sc, paid, LOSSES.index(source))))
        checkpoint(path, block)
    reused = len(block["timed"])
    if paid is not None:
        for run in runs[reused:]:
            row = dict(**run, **timed(sc, paid, LOSSES.index(run["source"]), run["method"]),
                       start_failed=False, host=host, session=session, when=stamp())
            found = check_timed(sc, paid, row, old.get((spec["farm"], run["source"], run["method"])))
            for text in found:
                print("Issue:", text, flush=True)
            block["issues"].extend(found)
            block["timed"].append(row)
            checkpoint(path, block)
    else:
        block["timed"] = []
    return block, reused


def main():
    assert __debug__ and all(os.environ.get(k) == "1" for k in C.P3_THREADS)
    manifest = contract()
    key = manifest["key"]
    store = DATA / key
    save_text(store / "manifest.json", encode(manifest) + "\n")
    runtime, host, session = Z.identity(), Z.host_id(), str(time.time_ns())
    start = time.perf_counter()
    rows = run_planning(store, key)
    print(f"Planning census: {len(rows):,} withdrawals | {(time.perf_counter() - start) / 60:.1f} min", flush=True)
    want = expected_cpu()
    if runtime["cpu"] != want:
        raise SystemExit(f"Timing stopped: this runtime has {runtime['cpu']!r}, notebook 11 ran on {want!r}. "
                         "Disconnect and delete the runtime, reconnect, and run again.")
    old = old_outcomes()
    warmed, blocks, calls = [False], [], 0
    farms = Z.design()
    for k, entry in enumerate(farms):
        block, reused = run_scale_farm(entry, k, key, store, runtime, host, session, warmed, old)
        blocks.append(block)
        calls += len(block["timed"])
        print(f"Farm {k + 1}/{len(farms)} ({entry['spec']['size']} panels) | {calls} timed calls | "
              f"{(time.perf_counter() - start) / 60:.1f} min", flush=True)
    save_text(store / "complete.json", encode(dict(key=key, farms=len(blocks), when=stamp())) + "\n")
    print("Complete", key, flush=True)


def load_all(manifest):
    key = manifest["key"]
    store = DATA / key
    assert (store / "complete.json").exists(), "Run the engine first."
    saved = json.loads((store / "planning.json").read_text())
    assert saved["key"] == key and digest(saved["rows"]) == saved["sha256"]
    blocks = [load_block(store / f"farm_{e['spec']['farm']:03d}.json", key, e["spec"]) for e in Z.design()]
    return saved["rows"], blocks


if __name__ == "__main__":
    main()
