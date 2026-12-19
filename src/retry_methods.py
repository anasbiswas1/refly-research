"""Exact recovery after simplifying the processing choices for a fixed route."""
from collections import defaultdict
from functools import reduce
from operator import and_, or_
import numpy as np
import config as C
from repair import (mask, bits, RepairIndex, route_frontier, row_scan, obstruction,
                    minimal_options, processing_search)
from agent import lost_jobs
from baselines import blocked_for
from compile import loss_kind, undominated
from pilot_scene import verify_plan
from pilot_methods import pairs, raw_tier, search as original_search


def cheapest(sc, raw_id, options, keep):
    """Filter by eligibility before calling. Each processing job belongs to one frame."""
    if not options:
        return []
    if any(not mask(b) & ~keep for b in options):
        return [()]
    prices = []
    parents = set()
    for bundle in options:
        j = bundle[-1]
        job = sc["jobs"][j]
        assert job["kind"] == "proc" and job["raw"] == raw_id and job["cost"] >= 0
        assert bundle[:-1] == (() if job["parent"] < 0 else (job["parent"],))
        assert not (keep >> j) & 1
        parents.add(bundle[:-1])
        prices.append((job["cost"], j, bundle))
    assert len(parents) == 1
    return [min(prices)[2]]


def independent_rows(rows):
    """Delete a row if every way to satisfy another row also satisfies it."""
    # Rows are unique antichains. Every bundle contains at most two jobs.
    covers = defaultdict(int)
    for i, row in enumerate(rows):
        for b in row:
            covers[b] |= 1 << i
    drop = 0
    for i, row in enumerate(rows):
        implied = (1 << len(rows)) - 1
        for b in row:
            hit = covers[b]
            for j in bits(b):
                hit |= covers.get(1 << j, 0)
            implied &= hit
            if implied == 1 << i:
                break
        drop |= implied & ~(1 << i)
    return tuple(r for i, r in enumerate(rows) if not (drop >> i) & 1)


def split_rows(rows):
    """Extract mandatory jobs and split residual rows by shared jobs."""
    forced = 0
    assert all(r and all(b >= 0 and b.bit_count() <= 2 for b in r) for r in rows)
    while True:
        reduced = {minimal_options(b & ~forced for b in r) for r in rows}
        reduced.discard((0,))
        more = reduce(or_, (reduce(and_, r) for r in reduced), 0)
        if not more:
            break
        forced |= more
    rows = independent_rows(tuple(sorted(reduced)))
    support = [reduce(or_, r) for r in rows]
    remaining = set(range(len(rows)))
    groups = []
    while remaining:
        start = min(remaining)
        remaining.remove(start)
        comp, jobs = [start], support[start]
        while True:
            linked = [i for i in sorted(remaining) if jobs & support[i]]
            if not linked:
                break
            comp.extend(linked)
            remaining.difference_update(linked)
            jobs |= reduce(or_, (support[i] for i in linked))
        groups.append(tuple(rows[i] for i in sorted(comp)))
    return forced, tuple(groups)


def price(parts, fees, cap, proved):
    """Reuse only exact component answers within this withdrawal and method."""
    answer, groups = parts
    used, complete = 0, True
    for group in groups:
        if group not in proved:
            remaining = None if cap is None else max(0, cap - used)
            jobs, done, count = processing_search(group, fees, remaining, None)
            used += count
            if done:
                proved[group] = jobs
            else:
                complete = False
        else:
            jobs = proved[group]
        assert not answer & jobs
        answer |= jobs
    return answer, complete, used


def compile_remaining(sc,f,K,B):
    # Only remove a panel after finding a surviving, fully paid pair.
    fc,fs=loss_kind(f)
    options=[]
    for i_raw,(r,prods) in enumerate(zip(sc["raws"],sc["products"])):
        allowed=[b for s,b in prods if s!=fs and r["cam"]!=fc and not mask(b)&B]
        options.append(cheapest(sc, i_raw, allowed, K))
    usable=np.array(list(map(bool,options)))
    rows=[]; keys=[]; missing=[]; free=0
    for i in range(sc["n"]):
        links=pairs(sc,i,usable)
        if not links:
            missing.append(i)
        elif any(options[x]==[()] and options[y]==[()] for x,y in links):
            free+=1
        else:
            rows.append(undominated(tuple(sorted(set(a+b))) for x,y in links for a in options[x] for b in options[y]))
            keys.append((i,f))
    assert free+len(rows)+len(missing)==sc["n"]
    return dict(sc=sc,fee=[j["cost"] for j in sc["jobs"]],rows=rows,row_key=keys,
                n_infeasible=len(missing),impossible=missing,required=[f])

def search(sc,paid,f,method,notify):
    if method in ("binary", "d", "multi"):
        return original_search(sc, paid, f, method, notify)
    assert method in ("a", "b", "c", "scan")
    L=lost_jobs(sc,f)
    K=paid & ~L
    B=blocked_for(sc,paid,L,method if method in C.POLICIES else "a")
    trips=mask(t["job"] for t in sc["trips"])
    best=None
    def publish(extra):
        nonlocal best
        assert not extra & (paid|B)
        jobs=list(bits(extra))
        score=((extra&trips).bit_count(),sum(sc['jobs'][j]['cost'] for j in jobs),jobs)
        if best is None or score<best:
            assert score[0]<=C.MAX_NEW_FLIGHTS and verify_plan(sc,f,K|extra)
            best=score
            notify("valid",dict(flights=score[0],cost100=score[1],jobs=jobs))
    def refuse(reason,**kwargs):
        assert raw_tier(sc,f,K,B) is None
        notify("proof",dict(result="refused",reason=reason,**kwargs))
    P=compile_remaining(sc,f,K,B)
    if P["n_infeasible"]:
        refuse("empty panel",panels=P["impossible"])
        return
    I=RepairIndex(P)
    if method=="scan":
        routes=row_scan(I,K,B)
        parts=[]
        for i in I.deficits(K):
            group=defaultdict(list)
            for g,ps in I.rows[i].items():
                if not g&B:
                    for p in ps:
                        if not p&B:group[g&~K].append(p&~K)
            parts.append(group)
    else:
        parts,zero,common=I.project(K,B)
        if zero: routes=[0]
        elif common: routes=[1<<j for j in bits(common)]
        else:
            notify("conflict",obstruction(I,K,B))
            parts,routes=route_frontier(I,K,B)
    if not routes:
        refuse("two flights insufficient")
        return
    tier=min(t.bit_count() for t in routes)
    notify("minimum",tier)
    choices=sorted((t for t in routes if t.bit_count()==tier),key=lambda t:(I.cost(t),t))
    # No memo is shared between workers, methods, sources, or repeated timings.
    reduced, proved, finished = {}, {}, set()
    nodes = 0
    for cap in (C.PRICE_CAP, C.PRICE_FOLLOWUP, None):
        pending = []
        for t in choices:
            route_cost = I.cost(t)
            if best and route_cost >= best[1]:
                break
            if t in finished:
                continue
            if t not in reduced:
                rows = set()
                for group in parts:
                    row = minimal_options(b for req, opts in group.items() if not req & ~t for b in opts)
                    assert row
                    if row != (0,):
                        rows.add(row)
                reduced[t] = split_rows(rows)
            forced, _ = reduced[t]
            lower = route_cost + I.cost(forced)
            if best and lower >= best[1]:
                continue
            val, done, count = price(reduced[t], I.fee, cap, proved)
            nodes += count
            if not best or I.cost(t | val) < best[1]:
                publish(t | val)
            if done:
                finished.add(t)
            else:
                pending.append(lower)
        lower = min([best[1], *pending])
        closed = lower == best[1]
        notify("bound", dict(cap=cap, closed=closed, upper100=best[1], lower100=lower,
                             component_proofs=len(proved), nodes=nodes))
        if closed:
            assert best[0] == tier
            notify("proof", dict(result="optimal", cost100=best[1]))
            return
    raise AssertionError("The uncapped pass left a component unresolved.")
