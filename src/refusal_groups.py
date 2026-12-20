"""Refusal groups: panels that no single new trip can help together.

A panel needs a new trip when none of its legal pairs can be completed from stored frames and
surviving work. Each legal pair needs one or two new trips. Its trip support is the set of new trips
in its smallest trip sets: a two-trip set that contains a one-trip set of the same panel is left out.
If k such panels have supports that share no trip, every repair flies at least k new trips. Each panel
needs one of its trip sets, and any trip set contains one of its smallest trip sets, so each panel
needs a trip from its own support, and no trip serves two of them.
"""
import numpy as np
import config as C
import retry_methods as RM
from compile import loss_kind
from pilot_methods import pairs

NODE_LIMIT = 200_000


def supports(P, trips, K):
    """(panel, support) for every compiled panel whose options all need a new trip.

    Options dominated by a smaller option are already removed. Any repair that uses a removed option
    also contains the smaller one, so it still hits the support built from the options that remain.
    """
    out = []
    for (panel, _), row in zip(P["row_key"], P["rows"]):
        need = [frozenset(j for j in b if j in trips and not (K >> j) & 1) for b in row]
        if need and all(need):
            out.append((int(panel), frozenset().union(*need)))
    return out


def search_disjoint(sets, size, limit=NODE_LIMIT):
    """Indices of `size` pairwise disjoint sets, or None. Small depth-first search on bit masks."""
    n = len(sets)
    if size <= 0:
        return []
    free = [0] * n
    for i in range(n):
        for j in range(i + 1, n):
            if not sets[i] & sets[j]:
                free[i] |= 1 << j
                free[j] |= 1 << i
    nodes = 0

    def grow(chosen, candidates):
        nonlocal nodes
        if len(chosen) == size:
            return chosen
        while candidates:
            if len(chosen) + candidates.bit_count() < size:
                return None
            nodes += 1
            if nodes > limit:
                return None
            j = candidates.bit_length() - 1
            candidates &= ~(1 << j)
            found = grow(chosen + [j], candidates & free[j])
            if found is not None:
                return found
        return None

    return grow([], (1 << n) - 1)


def find_group(items, size=None):
    """Smallest supports first, kept when they share no trip; then a search if short of `size`."""
    order = sorted(items, key=lambda x: (len(x[1]), x[0]))
    used, group = set(), []
    for panel, support in order:
        if not support & used:
            used |= support
            group.append(panel)
    if size is not None and len(group) < size:
        found = search_disjoint([s for _, s in order], size)
        if found is not None:
            group = [order[i][0] for i in found]
    return sorted(group)


def raw_parents(sc, f, K, B):
    """The new trip each usable raw frame needs (0 for none), by the rules of the independent tier check."""
    fc, fs = loss_kind(f)
    parent = []
    for r, products in zip(sc["raws"], sc["products"]):
        opts = [jobs for s, jobs in products if s != fs and r["cam"] != fc and all(not (B >> j) & 1 for j in jobs)]
        if not opts:
            parent.append(None)
        elif r["kind"] == "hist":
            parent.append(0)
        else:
            parent.append((1 << sc["trips"][r["trip"]]["job"]) & ~K)
    return parent


def raw_supports(sc, f, K, B, panels):
    """Trip support of each panel rebuilt from raw frames and the independent visibility.

    A pair needs at most two new trips. A two-trip set that contains a one-trip set of the same panel
    is left out, as in the compiled options. None marks a panel with a pair that needs no new trip;
    an empty mask marks a panel with no pair.
    """
    parent = raw_parents(sc, f, K, B)
    usable = np.array([p is not None for p in parent])
    out = {}
    for i in panels:
        needs = {parent[x] | parent[y] for x, y in pairs(sc, i, usable, True)}
        if 0 in needs:
            out[int(i)] = None
            continue
        single = 0
        for m in needs:
            if m.bit_count() == 1:
                single |= m
        support = single
        for m in needs:
            if m.bit_count() == 2 and not m & single:
                support |= m
        out[int(i)] = support
    return out


def check_group(sc, f, K, B, group):
    """True when every group panel has legal pairs, each pair needs a new trip, and no trip helps two panels."""
    if not group:
        return False
    seen = 0
    for support in raw_supports(sc, f, K, B, group).values():
        if not support or support & seen:
            return False
        seen |= support
    return True


def check_missing(sc, f, K, B, panels):
    """True when each listed panel has no legal pair in the raw frames."""
    if not panels:
        return False
    parent = raw_parents(sc, f, K, B)
    usable = np.array([p is not None for p in parent])
    return all(not pairs(sc, i, usable, True) for i in panels)


def search(sc, paid, f, method, notify):
    """REFLY's two-flight search ("a") or the row scan ("scan") with the refusal checked through a group.

    The search, its plans and its prices are those of retry_methods.search. Only the check that runs
    before a refusal changes: a confirmed group of three panels, or a confirmed missing pair, replaces
    the full check over every pair of trips, which remains the fallback.
    """
    assert method in ("a", "scan")
    trips = {t["job"] for t in sc["trips"]}
    kept = {}
    compile_original, tier_original = RM.compile_remaining, RM.raw_tier

    def compile_and_keep(sc_, f_, K_, B_):
        kept["P"] = compile_original(sc_, f_, K_, B_)
        return kept["P"]

    def checked(sc_, f_, K_, B_):
        P = kept["P"]
        if P["n_infeasible"]:
            panels = sorted(map(int, P["impossible"]))
            if check_missing(sc_, f_, K_, B_, panels):
                notify("certificate", dict(kind="no legal pair", panels=panels))
                return None
        else:
            group = find_group(supports(P, trips, K_), C.MAX_NEW_FLIGHTS + 1)
            if len(group) > C.MAX_NEW_FLIGHTS and check_group(sc_, f_, K_, B_, group):
                notify("certificate", dict(kind="group", panels=group))
                return None
        notify("certificate", dict(kind="full check"))
        return tier_original(sc_, f_, K_, B_)

    RM.compile_remaining, RM.raw_tier = compile_and_keep, checked
    try:
        RM.search(sc, paid, f, method, notify)
    finally:
        RM.compile_remaining, RM.raw_tier = compile_original, tier_original
