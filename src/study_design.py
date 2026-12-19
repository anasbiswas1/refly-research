"""Schedule identifiers only. This module never constructs a scene."""
import numpy as np
import pandas as pd
import config as C
from scene import seed_of


def base_order():
    names = list(C.P4_METHODS)
    rng = np.random.default_rng(seed_of(C.NS_TEST_V3, C.P4_ORDER_KEY))
    rng.shuffle(names)
    return tuple(names)


def schedule():
    # Seven losses and seven methods would lock each source to one order if
    # we rotated by global event number alone. Shift again at each new farm.
    order = base_order()
    assert len(order) == len(C.P4_SOURCES) == len(set(order))
    assert C.P4_PER * len(C.P4_STRATA) == C.P4_N
    rows = []
    for farm in range(C.P4_N):
        st, rep = divmod(farm, C.P4_PER)
        size, retention, assignment = C.P4_STRATA[st]
        for j, source in enumerate(C.P4_SOURCES):
            offset = (farm + j) % len(order)
            for pos, method in enumerate(order[offset:] + order[:offset]):
                rows.append(dict(farm=farm, stratum=st, rep=rep, size=size,
                    retention=retention, assignment=assignment, source=source,
                    method=method, position=pos, repeat=0,
                    uid=f"{farm:03d}_{source}_{method}_0"))
    table = pd.DataFrame(rows)
    check_order(table)
    return table


def check_order(table):
    n = len(C.P4_METHODS)
    assert len(table) == C.P4_N * len(C.P4_SOURCES) * n
    assert table.uid.is_unique and table.repeat.eq(0).all()
    assert set(table.farm) == set(range(C.P4_N))
    assert set(table.source) == set(C.P4_SOURCES)
    assert set(table.method) == set(C.P4_METHODS)
    assert set(table.position) == set(range(n))
    assert not table.duplicated(["farm","source","method"]).any()
    assert not table.duplicated(["farm","source","position"]).any()
    assert not table.duplicated(["farm","method","position"]).any()
    assert (table.stratum == table.farm // C.P4_PER).all()
    assert (table.rep == table.farm % C.P4_PER).all()
    for by in (["method","source"], ["stratum","method","source"]):
        counts = table.groupby(by+["position"]).size().unstack(fill_value=0)
        assert ((counts.max(axis=1) - counts.min(axis=1)) <= 1).all()
