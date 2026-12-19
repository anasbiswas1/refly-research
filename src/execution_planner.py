"""Plan the remaining work using only the current registry and receipts."""
import config as C
from repair import RepairIndex, bits, minimal_options, route_frontier
from pilot_methods import compile_remaining as greedy_problem, greedy_start, raw_tier
from pilot_scene import verify_plan
from retry_methods import compile_remaining, price, split_rows


def _bounded_price(index, parts, routes):
    """One bounded processing pass per minimum-flight route, in frozen order."""
    proved, unfinished = {}, []
    best, chosen = None, None
    for t in sorted(routes, key=lambda u: (index.cost(u), u)):
        flight_cost = index.cost(t)
        if best is not None and flight_cost >= best:
            break
        rows = set()
        for group in parts:
            row = minimal_options(p for need, options in group.items()
                                  if not need & ~t for p in options)
            assert row
            if row != (0,):
                rows.add(row)
        reduced = split_rows(rows)
        lower = flight_cost + index.cost(reduced[0])
        if best is not None and lower >= best:
            continue
        jobs, closed, _ = price(reduced, index.fee, C.PRICE_CAP, proved)
        total = index.cost(t | jobs)
        assert lower <= total
        if best is None or total < best:
            best, chosen = total, t | jobs
        if not closed:
            unfinished.append(lower)
    assert chosen is not None
    return chosen, min([best, *unfinished])


def plan(sc, f, keep, banned, remaining, method):
    """Plan a feasible suffix. Only exact methods certify a minimum dispatch tier."""
    assert method in ("a", "b", "c", "d")
    assert 0 <= remaining <= C.MAX_NEW_FLIGHTS == 2
    assert keep >= 0 and banned >= 0 and not keep & banned
    assert (keep | banned).bit_length() <= len(sc["jobs"])

    def refusal(status):
        if status != "greedy_refusal":
            witness = raw_tier(sc, f, keep, banned)
            assert witness is None or (status == "over_budget" and witness > remaining)
        return dict(jobs=None, status=status, tier=None, lower100=None, cost100=None)

    # Greedy retains all eligible processing choices and its original tie breaks.
    compile_now = greedy_problem if method == "d" else compile_remaining
    problem = compile_now(sc, f, keep, banned)
    if problem["n_infeasible"]:
        return refusal("empty_panel")
    index = RepairIndex(problem)
    if method == "d":
        extra = greedy_start(index, keep, banned, remaining, 0)
        if extra is None:
            return refusal("greedy_refusal")
        tier, lower, status = None, None, "greedy"
    else:
        parts, zero, common = index.project(keep, banned)
        if zero:
            tier, routes = 0, [0]
        elif common:
            tier, routes = 1, [1 << j for j in bits(common)]
        elif remaining == 2:
            parts, routes = route_frontier(index, keep, banned)
            tier = 2
        else:
            return refusal("over_budget")
        if tier > remaining or not routes:
            return refusal("over_budget")
        assert all(t.bit_count() == tier for t in routes)
        assert raw_tier(sc, f, keep, banned) == tier
        extra, lower = _bounded_price(index, parts, routes)
        status = "optimal" if lower == index.cost(extra) else "incumbent"
    assert not extra & (keep | banned)
    flights = (extra & index.trips).bit_count()
    assert flights <= remaining and (tier is None or tier == flights)
    assert verify_plan(sc, f, keep | extra)
    return dict(jobs=list(bits(extra)), status=status, tier=tier,
                lower100=lower, cost100=index.cost(extra))
