"""Four recovery policies from a common, paid mission. Development use only."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import config as C
from scene import LOSSES
from compile import compile_scene
from repair import (RepairIndex, bits, mask, route_frontier, row_scan,
                    obstruction, price_routes, repair)
from verify import strict_ok, check_all
from exchange import paired_panel, trip_greedy
from milp import direct_milp
from agent import lost_jobs, fingerprint, checkpoint, digest, save_text


def paid_state(farm):
    P, shared = paired_panel(farm, True, C.DEV_DISPATCH)
    sc = P["sc"]
    nominal = compile_scene(sc, [0])
    assert not nominal["n_infeasible"], ("nominal start failure", farm)
    paid = mask(np.flatnonzero(trip_greedy(nominal)))
    assert strict_ok(RepairIndex(nominal), paid)
    return sc, paid, shared


def origin(job, paid):
    """Classify at the time of withdrawal, before adding any recovery job."""
    if job["kind"] == "trip":
        return "flight"
    parent = job["parent"]
    return "historic" if parent < 0 else ("nominal" if paid & (1 << parent) else "fresh")


def blocked_for(sc, paid, loss_mask, policy):
    # A valid derivative costs nothing to keep even when replay is disabled.
    if policy not in C.POLICIES:
        raise ValueError(policy)
    block = loss_mask
    if policy in ("b", "c"):
        for j, job in enumerate(sc["jobs"]):
            if (paid >> j) & 1:
                continue
            kind = origin(job, paid)
            if kind == "historic" or (policy == "c" and kind == "nominal"):
                block |= 1 << j
    assert block & paid == loss_mask & paid
    return block


def exact_choice(I, K, B):
    missing = I.deficits(K)
    if not missing:
        return 0, dict(status="already valid", proof=True, tier=0)
    # Empty projected rows and a two-flight conflict have different meanings.
    _, replay, common = I.project(K, B)
    if replay or common:
        tier = 0 if replay else 1
        ban = B | (I.trips & ~K) if replay else B
        def solve(cap):
            pick, closed, _ = repair(I, K, ban, cap=cap)
            return pick, closed
        conflict = []
    else:
        conflict = obstruction(I, K, B)
        assert conflict
        parts, pairs = route_frontier(I, K, B)
        assert set(pairs) == set(row_scan(I, K, B))
        assert all(x.bit_count() == 2 for x in pairs)
        if not pairs:
            empty = [I.P["row_key"][i] for i, group in zip(missing, parts) if not group]
            return None, dict(status="catalogue infeasible" if empty else "more than two required",
                              proof=True, one_conflict=conflict, empty_rows=empty)
        tier = 2
        def solve(cap):
            pick, closed, _ = price_routes(I, parts, pairs, cap)
            return pick, closed
    pick, closed = solve(C.PRICE_CAP)
    first = I.cost(pick)
    first_closed = closed
    if not closed:
        pick, closed = solve(C.PRICE_FOLLOWUP)
    if not closed:
        # Development only. Confirm the price without an artificial node cutoff.
        pick, closed = solve(None)
    assert closed and (pick & I.trips).bit_count() == tier and I.cost(pick) <= first
    return pick, dict(status=("processing only","one flight","two flights")[tier],
                      proof=True, tier=tier, first_cost=first,
                      first_closed=first_closed, one_conflict=conflict)

def greedy_repair(I, keep, banned, max_new_flights):
    """Return the extra-job mask, or None when greedy finds no permitted proposal.

    Use None for max_new_flights only for an uncapped diagnostic. Never dispatch
    that diagnostic plan. The caller handles an impossible compiled scene.
    """
    if keep & banned:
        raise ValueError("Paid and blocked jobs must be disjoint.")
    jobs = I.P["sc"]["jobs"]
    estimate = I.fee.copy()
    for t in bits(I.trips & ~(keep | banned)):
        # Same estimate as v2, restricted to available processing services.
        by_raw = {}
        for j in bits(I.child[t] & ~banned & ~I.trips):
            by_raw.setdefault(jobs[j]["raw"], []).append(I.fee[j])
        estimate[t] += sum(sum(sorted(v)[:2]) for v in by_raw.values())

    # A new trip brings its eligible processing jobs. A paid trip is already
    # available, so any unpaid processing on its frames is priced separately.
    grouped = {}
    missing = I.deficits(keep)
    for k, i in enumerate(missing):
        for bundle in I.P["rows"][i]:
            if any((banned >> j) & 1 for j in bundle):
                continue
            key = tuple(j for j in bundle if not ((keep >> j) & 1)
                        and (jobs[j]["parent"] < 0 or (keep >> jobs[j]["parent"]) & 1))
            assert 1 <= len(key) <= 2
            grouped[key] = grouped.get(key, 0) | (1 << k)

    picked = set()
    while True:
        residual = {}
        for key, rows in grouped.items():
            left = tuple(j for j in key if j not in picked)
            residual[left] = residual.get(left, 0) | rows
        done = residual.pop((), 0)
        if done.bit_count() == len(missing):
            break
        used = sum((I.trips >> j) & 1 for j in picked)
        options = {}
        for key, rows in residual.items():
            flights = used + sum((I.trips >> j) & 1 for j in key)
            if max_new_flights is not None and flights > max_new_flights:
                continue
            if rows & ~done:
                options[key] = rows & ~done
        if not options:
            return None

        def rank(key):
            hit = options[key]
            if len(key) == 2:
                hit |= options.get((key[0],), 0) | options.get((key[1],), 0)
            cost = sum(estimate[j] for j in key)
            return cost / hit.bit_count(), cost, key

        picked.update(min(options, key=rank))

    # Prune at true prices. A paid job is never removed or charged again.
    extra = 0
    for j in picked:
        extra |= I.child.get(j, 1 << j) & ~banned
    assert not extra & (keep | banned)
    for j in sorted(bits(extra), key=lambda x: (-I.fee[x], x)):
        if (extra >> j) & 1:
            trial = extra & ~I.child.get(j, 1 << j)
            if not I.deficits(keep | trial):
                extra = trial
    assert max_new_flights is None or (extra & I.trips).bit_count() <= max_new_flights
    assert strict_ok(I, keep | extra)
    return extra

def verify_extra(I, K, B, extra, policy, paid):
    assert extra >= 0 and not extra & (paid | B)
    assert not K & B and strict_ok(I, K | extra)
    kinds = [origin(I.P["sc"]["jobs"][j], paid) for j in bits(extra)]
    if policy in ("b", "c"):
        assert "historic" not in kinds
    if policy == "c":
        assert "nominal" not in kinds
    return dict(flights=kinds.count("flight"), cost100=I.cost(extra),
                new_jobs=list(bits(extra)), historic=kinds.count("historic"),
                nominal=kinds.count("nominal"), fresh=kinds.count("fresh"))


def compute_event(farm, sc, paid, shared, f):
    source = LOSSES[f]
    cause = "service" if source in C.SERVICES else "camera"
    loss = lost_jobs(sc, f)
    K = paid & ~loss
    R = compile_scene(sc, [f])
    assert R["n_trivial"] + len(R["rows"]) + R["n_infeasible"] == sc["n"]
    I = RepairIndex(R) if not R["n_infeasible"] else None
    bans = {p:blocked_for(sc, paid, loss, p) for p in C.POLICIES}
    assert bans["a"] == bans["d"] == loss
    assert bans["a"] & ~bans["b"] == bans["b"] & ~bans["c"] == 0
    result = []
    for p, B in bans.items():
        row = dict(farm=farm, source=source, cause=cause, policy=p, shared=shared,
                   paid_jobs=list(bits(paid)), kept_jobs=list(bits(K)), blocked_count=B.bit_count(),
                   sunk100=sum(sc["jobs"][j]["cost"] for j in bits(paid)),
                   flights=None, cost100=None, verified=False, proof=False,
                   extended_flights=None, extended_cost100=None, extended_kind="unavailable")
        if I is None:
            row.update(status="catalogue infeasible", empty_rows=sorted(R["impossible"]), proof=True)
            result.append(row)
            continue
        if p == "d":
            pick = greedy_repair(I, K, B, C.MAX_NEW_FLIGHTS)
            row["status"] = "greedy refusal" if pick is None else "verified proposal"
        else:
            pick, info = exact_choice(I, K, B)
            row.update(info)
        if pick is not None:
            row.update(verify_extra(I,K,B,pick,p,paid))
            assert row["flights"] <= C.MAX_NEW_FLIGHTS
            row.update(verified=True, extended_kind="within cap",
                       extended_flights=row["flights"], extended_cost100=row["cost100"])
        elif row["status"] == "more than two required":
            # Sensitivity only. The operational decision remains a refusal.
            z = direct_milp(sc, f, K, B, seconds=C.EXTENDED_SECONDS,
                            flight_limit=(I.trips & ~(K | B)).bit_count())
            assert z["mip_status"] != "infeasible"
            row["extended_kind"] = z["mip_status"]
            if z["mip_status"] == "optimal":
                alt = verify_extra(I,K,B,mask(z["mip_jobs"]),p,paid)
                assert alt["flights"] == z["mip_trips"] > C.MAX_NEW_FLIGHTS
                assert alt["cost100"] == z["mip_cost"]
                row.update(extended_flights=alt["flights"], extended_cost100=alt["cost100"],
                           extended_jobs=alt["new_jobs"])
        elif p == "d":
            alt = greedy_repair(I, K, B, None)
            if alt is not None:
                value = verify_extra(I,K,B,alt,p,paid)
                row.update(extended_kind="separate greedy run", extended_flights=value["flights"],
                           extended_cost100=value["cost100"], extended_jobs=value["new_jobs"])
        result.append(row)
    return result


def check_event(rows, farm, f, paid, reference):
    assert [row["policy"] for row in rows] == list(C.POLICIES)
    a,b,c,d = rows
    assert len({tuple(r["kept_jobs"]) for r in rows}) == 1
    assert len({r["sunk100"] for r in rows}) == len({r["shared"] for r in rows}) == 1
    assert all(r["farm"] == farm and r["source"] == LOSSES[f] and
               r["paid_jobs"] == list(bits(paid)) for r in rows)
    assert a["status"] == reference["result"]
    assert a["flights"] == reference["trips"]
    assert a["cost100"] == reference.get("mip_cost")
    assert all(r["proof"] for r in [a,b,c])
    for r in rows:
        assert r["verified"] == (r["flights"] is not None) == (r["cost100"] is not None)
        if r["verified"]:
            assert 0 <= r["flights"] <= C.MAX_NEW_FLIGHTS and r["cost100"] >= 0
    for x,y in ((a,b),(b,c),(a,d)):
        for prefix in ("", "extended_"):
            u, w = prefix+"flights", prefix+"cost100"
            if y[u] is None:
                continue
            if prefix and x[u] is None and x["extended_kind"] in {"limit","unresolved"}:
                continue
            assert x[u] is not None and x[u] <= y[u], (farm, f, x, y)
            if x[u] == y[u]:
                assert x[w] <= y[w], (farm, f, x, y)


def run_farm(farm):
    reference = {r["source"]:r for r in json.loads(C.V2_RECORDS.read_text())["milp"] if r["farm"] == farm}
    sc, paid, shared = paid_state(farm)
    assert all(row["initial_jobs"] == list(bits(paid)) for row in
               json.loads(C.V2_RECORDS.read_text())["responses"] if row["farm"] == farm)
    key = fingerprint(("baselines",))
    records, reused = [], 0
    for f in C.DEV_LOSSES:
        def validate(rows):
            check_event(rows, farm, f, paid, reference[LOSSES[f]])
        rows, hit = checkpoint(C.BASE_CACHE, key, f"farm_{farm:02d}_loss_{f}",
                              lambda: compute_event(farm,sc,paid,shared,f), validate)
        records.extend(rows)
        reused += int(hit)
    print(f"Farm {farm} complete. Resumed {reused} of {len(C.DEV_LOSSES)} withdrawals.", flush=True)
    return records
