"""Scale study. The planning generator, trip catalogue and service withdrawals on farms of 128 to 2,048 panels."""
import os
import config as C
if __name__ == "__main__":
    for name in C.P3_THREADS:
        os.environ[name] = "1"
import json
import time
import platform
import traceback
import hashlib
import multiprocessing as mp
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import scipy
import pilot_scene
from scene import seed_of, LOSSES
from repair import mask, bits, RepairIndex
from pilot_methods import nominal_greedy, binary, greedy_start, compile_remaining as greedy_rows
from compile import compile_scene
from retry_methods import search
from agent import lost_jobs, digest, save_text
from baselines import blocked_for
from pilot_scene import verify_plan
import sensitivity as S

STAGE = "11_scale"
NAMESPACE = "refly3-scale"
FIXTURE = "refly3-scale-fixture"
# Rows x panels per row. The 128-panel layout is the planning study's larger layout.
LAYOUTS = {128: (8, 16), 256: (16, 16), 512: (16, 32), 1024: (32, 32), 2048: (32, 64)}
assert all(C.P3_LAYOUTS.get(n, shape) == shape for n, shape in LAYOUTS.items())
# generate() reads this module-level name at call time; the frozen config dict is left unchanged.
pilot_scene.P3_LAYOUTS = {**C.P3_LAYOUTS, **LAYOUTS}
STRATA = tuple((n, r, a) for n in LAYOUTS for r in C.CFG["retention"] for a in C.CFG["concentration"])
PER = 3
CAPPED = ("a", "scan", "binary")
FREE = ("a_free", "c_free", "d_free", "binary_free")
METHODS = CAPPED + FREE
POLICY = dict(a="a", scan="a", binary="a", a_free="a", c_free="c", d_free="d", binary_free="a")
LIMIT = 30
READ = (C.P4_SECONDS, LIMIT)
REPORTS, DATA, FIGURES = C.REPORTS / STAGE, C.DATA / STAGE, C.FIGURES / STAGE
PROTOCOL = C.DOCS / "scale_11.md"
CODE = ("scale_study", "scale_report")
USED = {C.NS_TIMING, C.NS_TEST, C.NS_STRESS, C.NS_DEV, C.NS_TIMING_V3, C.NS_TEST_V3,
        C.NS_STRESS_V3, C.NS_TIMING_RETRY, C.P3_WARM}
assert not {NAMESPACE, FIXTURE} & USED and NAMESPACE != FIXTURE


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def design(per=PER, namespace=NAMESPACE):
    methods = list(METHODS)
    np.random.default_rng(seed_of(namespace, "order")).shuffle(methods)
    farms, event = [], 0
    for st, (size, retention, assignment) in enumerate(STRATA):
        for rep in range(per):
            farm = len(farms)
            seeds = {k: seed_of(namespace, st, rep, k) for k in C.P3_STREAMS}
            spec = dict(farm=farm, stratum=st, rep=rep, size=size, retention=retention,
                        assignment=assignment, seeds=seeds)
            runs = []
            for source in C.SERVICES:
                k = event % len(methods)
                order = methods[k:] + methods[:k]
                event += 1
                for j, method in enumerate(order):
                    runs.append(dict(farm=farm, size=size, source=source, method=method, position=j,
                                     uid=f"{farm:03d}_{source}_{method}"))
            farms.append(dict(spec=spec, runs=runs))
    return farms


def contract():
    farms = design()
    seeds = [s for e in farms for s in e["spec"]["seeds"].values()]
    assert len(seeds) == len(set(seeds)) == len(STRATA) * PER * len(C.P3_STREAMS)
    tasks = [r for e in farms for r in e["runs"]]
    assert len(tasks) == len({t["uid"] for t in tasks}) == len(farms) * len(C.SERVICES) * len(METHODS)
    modules = sorted(set(C.P3B_MODULES) | {"sensitivity", "scale_study"})
    body = dict(namespace=NAMESPACE, layouts={str(k): v for k, v in LAYOUTS.items()}, per=PER,
                methods=list(METHODS), limit=LIMIT, read=list(READ), max_new_flights=C.MAX_NEW_FLIGHTS,
                protocol=sha(PROTOCOL), code={m: sha(C.SRC / (m + ".py")) for m in modules}, farms=farms)
    return dict(key=digest(body), plan=body)


def scene_for(spec):
    sc = pilot_scene.validated(spec)
    nominal = compile_scene(sc, [0])
    missing = sorted({int(s) for s, _ in nominal["impossible"]})
    paid = None
    if not missing:
        paid = mask(np.flatnonzero(nominal_greedy(nominal)))
        assert verify_plan(sc, 0, paid)
    return sc, paid, missing


def masks(sc, paid, f, method):
    loss = lost_jobs(sc, f)
    return paid & ~loss, blocked_for(sc, paid, loss, POLICY[method])


def unlimited(sc, paid, f, method, notify, deadline):
    """Two exact stages on the compiled panel requirements: fewest new trips, then the lowest bill."""
    policy = POLICY[method]
    trips = {t["job"] for t in sc["trips"]}
    rows, empty = S.panels(sc, paid, f, policy)
    if empty:
        notify("proof", dict(result="refused", reason="empty panel", panels=empty))
        return
    left = lambda: max(0.1, deadline - time.perf_counter())
    stage = "count"
    try:
        count = S.optimize(S.projected(rows, trips), trips, {j: 1 for j in trips}, seconds=left())
        notify("minimum", count["value"])
        stage = "price"
        bill = S.optimize(rows, trips, [q["cost"] for q in sc["jobs"]], fixed=count["value"], seconds=left())
    except RuntimeError as error:
        if not str(error).startswith("Open solve"):
            raise
        notify("open", dict(stage=stage))
        return
    flights, cost, _ = S.verified(sc, paid, f, policy, bill["jobs"])
    assert (flights, cost) == (count["value"], bill["value"])
    notify("valid", dict(flights=flights, cost100=cost, jobs=bill["jobs"]))
    notify("proof", dict(result="optimal", cost100=cost))


def other(sc, paid, f, method, notify, deadline):
    K, B = masks(sc, paid, f, method)
    trips = mask(t["job"] for t in sc["trips"])
    best = [None]

    def publish(extra):
        assert not extra & (paid | B)
        jobs = list(bits(extra))
        score = ((extra & trips).bit_count(), sum(sc["jobs"][j]["cost"] for j in jobs), jobs)
        if best[0] is None or score < best[0]:
            assert verify_plan(sc, f, K | extra)
            best[0] = score
            notify("valid", dict(flights=score[0], cost100=score[1], jobs=jobs))

    if method == "d_free":
        P = greedy_rows(sc, f, K, B)
        if P["n_infeasible"]:
            notify("proof", dict(result="refused", reason="empty panel", panels=sorted(map(int, P["impossible"]))))
            return
        extra = greedy_start(RepairIndex(P), K, B, None, 0)
        if extra is not None:
            publish(extra)
        return
    assert method == "binary_free"
    rec = binary(sc, f, K, B, seconds=max(0.1, deadline - time.perf_counter()), flight_limit=len(sc["trips"]))
    notify("solver", {k: v for k, v in rec.items() if k != "mip_jobs"})
    if rec["mip_status"] == "infeasible":
        notify("proof", dict(result="refused", reason="empty panel"))
        return
    if "mip_jobs" in rec:
        publish(mask(rec["mip_jobs"]))
    if rec["mip_status"] == "optimal":
        assert best[0][:2] == (rec["mip_trips"], rec["mip_cost"])
        notify("minimum", best[0][0])
        notify("proof", dict(result="optimal", cost100=best[0][1]))


def run_method(sc, paid, f, method, notify, deadline):
    if method in CAPPED:
        search(sc, paid, f, method, notify)
    elif method in ("a_free", "c_free"):
        unlimited(sc, paid, f, method, notify, deadline)
    else:
        other(sc, paid, f, method, notify, deadline)


def child(conn, sc, paid, f, method):
    try:
        conn.send(("ready", 0, None))
        conn.recv()
        start = time.perf_counter()

        def send(kind, value):
            conn.send((kind, time.perf_counter() - start, value))
        run_method(sc, paid, f, method, send, start + LIMIT)
        send("end", None)
    except BaseException:
        conn.send(("error", 0, traceback.format_exc()))
    finally:
        conn.close()


def timed(sc, paid, f, method, limit=LIMIT):
    """One killable worker. The clock starts after the fork and includes compiling the withdrawal."""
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
                # Recorded and reported as an issue; the run continues with the next call.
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


KINDS = {"valid", "minimum", "proof", "bound", "solver", "conflict", "open"}


def check_row(sc, paid, row):
    """Recheck every reported plan from raw records, outside the worker."""
    seq = row["trace"]
    if row["start_failed"]:
        assert row["elapsed"] is None and not seq and not row["timeout"]
        return
    assert 0 <= row["elapsed"] <= LIMIT and (not row["timeout"] or row["elapsed"] == LIMIT)
    assert not (row["timeout"] and row.get("error"))
    times = [x["t"] for x in seq]
    assert times == sorted(times) and all(0 <= t <= row["elapsed"] for t in times)
    assert all(x["kind"] in KINDS for x in seq)
    proofs = [x for x in seq if x["kind"] == "proof"]
    assert len(proofs) <= 1 and (not proofs or proofs[0] is seq[-1])
    minima = [x["value"] for x in seq if x["kind"] == "minimum"]
    assert len(minima) <= 1
    if row["method"] in CAPPED:
        assert all(0 <= v <= C.MAX_NEW_FLIGHTS for v in minima)
    f = LOSSES.index(row["source"])
    K, B = masks(sc, paid, f, row["method"])
    previous = None
    for x in seq:
        if x["kind"] != "valid":
            continue
        v = x["value"]
        jobs = v["jobs"]
        assert jobs == sorted(set(jobs)) and all(0 <= j < len(sc["jobs"]) for j in jobs)
        extra = mask(jobs)
        assert not extra & (paid | B)
        assert v["cost100"] == sum(sc["jobs"][j]["cost"] for j in jobs)
        assert v["flights"] == sum(sc["jobs"][j]["kind"] == "trip" for j in jobs)
        if row["method"] in CAPPED:
            assert v["flights"] <= C.MAX_NEW_FLIGHTS
        assert verify_plan(sc, f, K | extra)
        score = (v["flights"], v["cost100"], jobs)
        assert previous is None or score < previous
        previous = score
    vals = [x["value"] for x in seq if x["kind"] == "valid"]
    if proofs:
        cert = proofs[0]["value"]
        if cert["result"] == "refused":
            assert not vals and not minima and cert["reason"]
        else:
            assert cert["result"] == "optimal" and vals and minima
            assert vals[-1]["cost100"] == cert["cost100"] and vals[-1]["flights"] == minima[0]
    if not row["timeout"] and not row.get("error") and row["method"] in ("a", "scan", "a_free", "c_free"):
        assert proofs or any(x["kind"] == "open" for x in seq), row["uid"]


def outcome(row):
    """Proved (flights, cost), a refusal, or None when the call ended without a proof."""
    proof = next((x["value"] for x in row["trace"] if x["kind"] == "proof"), None)
    if proof is None:
        return None
    if proof["result"] == "refused":
        reason = proof["reason"]
        if reason == "binary infeasible":
            solver = next(x["value"] for x in row["trace"] if x["kind"] == "solver")
            reason = "empty panel" if solver.get("mip_reason") == "empty geometric row" else "two flights insufficient"
        return ("refused", reason)
    last = [x["value"] for x in row["trace"] if x["kind"] == "valid"][-1]
    return (last["flights"], last["cost100"])


def check_withdrawal(rows):
    """Exact methods must agree; the uncapped minimum fixes the capped answer. Returns the issues found."""
    by = {r["method"]: r for r in rows}
    assert set(by) == set(METHODS)
    issues = [f"worker error in {m}: " + by[m]["error"].strip().splitlines()[-1] for m in METHODS if by[m].get("error")]
    if any(r["start_failed"] for r in rows):
        return issues
    out = {m: outcome(r) for m, r in by.items()}
    capped = {out[m] for m in CAPPED if out[m] is not None}
    if len(capped) > 1:
        issues.append(f"two-flight methods disagree: {sorted(map(str, capped))}")
    free = {out[m] for m in ("a_free", "binary_free") if out[m] is not None}
    if len(free) > 1:
        issues.append(f"uncapped REFLY and MILP disagree: {sorted(map(str, free))}")
    a = out["a_free"]
    if a is not None and out["a"] is not None:
        expected = a if a[0] == "refused" or a[0] <= C.MAX_NEW_FLIGHTS else ("refused", "two flights insufficient")
        if out["a"] != expected:
            issues.append(f"capped REFLY {out['a']} differs from the uncapped minimum {a}")
    minimum = next((x["value"] for x in by["a_free"]["trace"] if x["kind"] == "minimum"), None)
    if minimum is not None:
        for m in ("c_free", "d_free", "binary_free"):
            for x in by[m]["trace"]:
                if x["kind"] == "valid" and x["value"]["flights"] < minimum:
                    issues.append(f"{m} plan with {x['value']['flights']} flights below the minimum {minimum}")
    return issues


def identity():
    cpu = next((l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                if l.startswith("model name")), platform.machine())
    return dict(cpu=cpu, python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                platform=platform.machine(), threads=1, limit=LIMIT)


def host_id():
    p = Path("/proc/sys/kernel/random/boot_id")
    return digest([platform.node(), p.read_text().strip() if p.exists() else platform.node()])


def memory():
    return next((int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()
                 if l.startswith("MemAvailable")), None)


def warm():
    spec = dict(size=128, retention=C.CFG["retention"][1], assignment="balanced",
                seeds={k: seed_of(FIXTURE, 128, k) for k in C.P3_STREAMS})
    sc, paid, missing = scene_for(spec)
    assert paid is not None
    for m in METHODS:
        timed(sc, paid, LOSSES.index(C.SERVICES[0]), m)


def load(path, key, entry):
    saved = json.loads(path.read_text())
    block = saved["block"]
    assert digest(block) == saved["sha256"], f"Checksum mismatch at {path}"
    assert block["key"] == key and block["spec"] == entry["spec"]
    assert len(block["rows"]) <= len(entry["runs"])
    for task, row in zip(entry["runs"], block["rows"]):
        assert all(row[k] == v for k, v in task.items()), task["uid"]
    return block


def checkpoint(path, block):
    save_text(path, encode(dict(sha256=digest(block), block=block)))


def finish(block, entry):
    assert len(block["rows"]) == len(entry["runs"])
    issues = {s: check_withdrawal([r for r in block["rows"] if r["source"] == s]) for s in C.SERVICES}
    if block.get("issues") is None:
        block["issues"] = issues
    assert block["issues"] == issues
    for s, found in issues.items():
        for text in found:
            print(f"Issue on farm {block['spec']['farm']} {s}: {text}", flush=True)
    return block


def run_farm(entry, key, store, runtime, host, session, warmed):
    spec = entry["spec"]
    path = store / f"farm_{spec['farm']:03d}.json"
    block = load(path, key, entry) if path.exists() else None
    if block:
        complete = len(block["rows"]) == len(entry["runs"])
        if block["runtime"] != runtime or (not complete and block["host"] != host):
            dest = store / "previous" / session / path.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            path.rename(dest)
            print("Kept an earlier block aside after a runtime or host change:", dest.name, flush=True)
            block = None
        elif complete:
            had = "issues" in block
            finish(block, entry)
            if not had:
                checkpoint(path, block)
            return block, len(block["rows"])
    if not warmed[0]:
        warm()
        warmed[0] = True
    t0 = time.perf_counter()
    sc, paid, missing = scene_for(spec)
    setup = time.perf_counter() - t0
    header = dict(spec=spec, key=key, runtime=runtime, host=host, missing=missing,
                  paid=None if paid is None else hex(paid),
                  scene=dict(panels=sc["n"], raws=len(sc["raws"]), trips=len(sc["trips"]), jobs=len(sc["jobs"])))
    if block is None:
        block = dict(header, created=stamp(), setup_s=setup, rows=[])
    else:
        assert all(block[k] == v for k, v in header.items())
        for row in block["rows"]:
            check_row(sc, paid, row)
    reused = len(block["rows"])
    for task in entry["runs"][reused:]:
        f = LOSSES.index(task["source"])
        result = dict(trace=[], elapsed=None, timeout=False) if paid is None else timed(sc, paid, f, task["method"])
        row = dict(**task, **result, start_failed=paid is None, host=host, session=session,
                   when=stamp(), free_kib=memory())
        check_row(sc, paid, row)
        block["rows"].append(row)
        checkpoint(path, block)
    finish(block, entry)
    checkpoint(path, block)
    return block, reused


def main():
    assert __debug__ and all(os.environ.get(k) == "1" for k in C.P3_THREADS)
    manifest = contract()
    key = manifest["key"]
    store = DATA / key
    save_text(store / "manifest.json", encode(manifest) + "\n")
    runtime, host, session = identity(), host_id(), str(time.time_ns())
    warmed, blocks, reused, start = [False], [], 0, time.perf_counter()
    farms = manifest["plan"]["farms"]
    for entry in farms:
        block, count = run_farm(entry, key, store, runtime, host, session, warmed)
        reused += count
        blocks.append(block)
        print(f"Farm {len(blocks)}/{len(farms)} ({entry['spec']['size']} panels) | "
              f"{sum(len(b['rows']) for b in blocks):,} calls | {reused:,} reused | "
              f"{(time.perf_counter() - start) / 60:.1f} min", flush=True)
    for entry, block in zip(farms, blocks):
        assert digest(load(store / f"farm_{entry['spec']['farm']:03d}.json", key, entry)) == digest(block)
    save_text(store / "complete.json", encode(dict(key=key, farms=len(blocks), when=stamp())) + "\n")
    print("Complete", key, flush=True)


def load_all(manifest):
    key = manifest["key"]
    store = DATA / key
    assert (store / "complete.json").exists(), "Run the engine first."
    out = []
    for entry in manifest["plan"]["farms"]:
        out.append(finish(load(store / f"farm_{entry['spec']['farm']:03d}.json", key, entry), entry))
    return out


if __name__ == "__main__":
    main()
