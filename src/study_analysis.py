"""Paired, farm-cluster analysis for the main two-flight window."""
import numpy as np
import pandas as pd
import config as C

KEY = ["farm", "source"]


def prepare(records, order):
    """Expect one validated deadline snapshot for each scheduled method."""
    keys = ["uid","farm","stratum","size","source","method","position","repeat"]
    assert len(records) == len(order) and records.uid.is_unique and order.uid.is_unique
    assert records.repeat.eq(0).all() and records.deadline.eq(C.P4_SECONDS).all()
    df = records.copy()
    pd.testing.assert_frame_equal(df[keys].sort_values("uid").reset_index(drop=True),
        order[keys].sort_values("uid").reset_index(drop=True),check_dtype=False)
    assert not df.duplicated(KEY + ["method"]).any()
    assert df.groupby(KEY).size().eq(len(C.P4_METHODS)).all()
    assert df.groupby(KEY).method.nunique().eq(len(C.P4_METHODS)).all()
    assert set(df.method) == set(C.P4_METHODS)
    assert set(df.source) <= set(C.P4_SOURCES)
    for col in ("start_failed","solved","proved","censored"):
        assert pd.api.types.is_bool_dtype(df[col]) and df[col].notna().all()
    assert df.groupby("farm").start_failed.nunique().max() == 1
    assert df.groupby("farm").stratum.nunique().max() == 1
    assert df.groupby("farm").input.nunique(dropna=False).max() == 1
    assert df.loc[~df.start_failed,"input"].notna().all()
    assert df.groupby(KEY).affected.nunique(dropna=False).max() == 1
    assert df.loc[~df.start_failed,"affected"].isin([True,False]).all()
    assert df.loc[df.start_failed,"affected"].isna().all()
    assert df.status.isin(["optimal","refused","verified","open","censored",
                           "greedy refusal","start failure"]).all()
    assert df.start_failed.eq(df.status.eq("start failure")).all()
    assert df.solved.eq(df.status.isin(["optimal","verified"])).all()
    assert df.proved.eq(df.status.isin(["optimal","refused"])).all()
    assert not (df.proved & df.censored).any()
    assert df.status.eq("censored").eq(df.censored & ~df.solved).all()
    # The shared empty-panel check can prove a refusal before greedy starts.
    assert not (df.method.isin(["d","multi"]) & df.proved & df.solved).any()
    assert not (df.status.eq("greedy refusal") & ~df.method.isin(["d","multi"])).any()
    for name in ("flights","cost100"):
        df[name] = pd.to_numeric(df[name], errors="raise")
        assert df[name].notna().eq(df.solved).all()
        val = df.loc[df.solved,name]
        assert np.isfinite(val).all() and val.ge(0).all() and val.mod(1).eq(0).all()
    assert df.loc[df.solved,"flights"].le(C.MAX_NEW_FLIGHTS).all()
    for status, key in (("solved","first_s"),("proved","proof_s")):
        assert df[key].notna().eq(df[status]).all()
        assert df.loc[df[status],key].between(0,C.P4_SECONDS).all()
    closed = df.solved & df.proved
    assert df.loc[closed,"first_s"].le(df.loc[closed,"proof_s"]).all()
    return df


def comparisons(df):
    """Build paired rows on the same paid state. Never assign a cost to failure."""
    wide = df.set_index(["method", *KEY]).sort_index()
    m = {p:wide.loc[p] for p in C.P4_METHODS}
    a = m["a"]
    for q in m.values():
        assert q.index.equals(a.index)
    for left, right in (("a","b"),("b","c"),("a","c"),("a","d"),
                        ("a","multi"),("a","binary"),("a","scan"),
                        ("binary","a"),("scan","a"),("binary","scan"),("scan","binary")):
        x, y = m[left], m[right]
        assert not (x.proved & ~x.solved & y.solved).any(), (left,right,"false refusal")
        cheaper = (y.flights < x.flights) | ((y.flights == x.flights) & (y.cost100 < x.cost100))
        assert not (x.proved & x.solved & y.solved & cheaper).any(), (left,right,"false optimum")
    for q in ("d","multi"):
        assert not (m[q].proved & ~m[q].solved & a.solved).any()
    out = []
    for p, q in [("a",q) for q in C.P4_METHODS if q!="a"] + [("b","c")]:
        x, y = m[p], m[q]
        matched = x.solved & y.solved
        b1 = (1+C.MAX_NEW_FLIGHTS-x.flights).where(x.solved,0)
        b2 = (1+C.MAX_NEW_FLIGHTS-y.flights).where(y.solved,0)
        pair = x[["stratum","size","affected","start_failed"]].copy()
        pair["left"], pair["right"] = p,q
        pair["available"], pair["matched"] = x.solved, matched
        pair["only_left"], pair["only_right"] = x.solved & ~y.solved, y.solved & ~x.solved
        pair["neither"] = ~x.solved & ~y.solved
        pair["joint_cost_proof"] = matched & x.proved & y.proved
        pair["both_decided"] = x.proved & y.proved
        pair["flights_saved"] = y.flights - x.flights
        pair["cost100_saved"] = y.cost100 - x.cost100
        pair["budget_gain"] = b1 - b2
        pair["equal_flights"] = matched & pair.flights_saved.eq(0)
        pair["extra_flights"] = matched & pair.flights_saved.gt(0)
        pair["heuristic_refusal"] = x.solved & y.status.eq("greedy refusal")
        pair["timeout_no_plan"] = x.solved & ~y.solved & y.censored
        pair["no_plan"] = pair.only_left
        pair["disadvantage"] = pair.extra_flights | pair.no_plan
        pair["adverse_cost"] = matched & pair.cost100_saved.lt(0)
        pair["adverse_flights"] = matched & pair.flights_saved.lt(0)
        pair["left_status"], pair["right_status"] = x.status,y.status
        pair["left_censored"], pair["right_censored"] = x.censored,y.censored
        pair["proof_delta_s"] = y.proof_s - x.proof_s
        pair["first_delta_s"] = y.first_s - x.first_s
        pair = pair.reset_index()
        pair["cause"] = np.where(pair.source.isin(C.SERVICES),"service","camera")
        out.append(pair)
    pairs = pd.concat(out,ignore_index=True)
    budget = pairs.pivot(index=KEY,columns=["left","right"],values="budget_gain")
    assert (budget["a","b"] + budget["b","c"] == budget["a","c"]).all()
    return pairs


def endpoints(pairs):
    """Return farm totals. Zeros below are empty sums, never prices for refusals."""
    svc = pairs[pairs.cause.eq("service") & pairs.left.eq("a")]
    c = svc[svc.right.eq("c")].set_index(KEY).sort_index()
    d = svc[svc.right.eq("d")].set_index(KEY).sort_index()
    assert len(c) and c.index.equals(d.index)
    assert c.groupby(level="farm").size().eq(len(C.SERVICES)).all()
    assert c.flights_saved.notna().eq(c.matched).all()
    assert c.cost100_saved.notna().eq(c.matched).all()
    t = pd.DataFrame(dict(stratum=c.stratum, scheduled=1,
        flights=c.flights_saved.where(c.matched,0),
        cost100=c.cost100_saved.where(c.matched,0),
        matched=c.matched.astype(int), optimal=c.joint_cost_proof.astype(int),
        optimal_flights=c.flights_saved.where(c.joint_cost_proof,0),
        optimal_cost100=c.cost100_saved.where(c.joint_cost_proof,0),
        completion=c.only_left.astype(int)-c.only_right.astype(int),
        disadvantage=d.disadvantage.astype(int), available=d.available.astype(int)))
    return t.reset_index().groupby(["stratum","farm"],as_index=False).sum(numeric_only=True)


def bootstrap(farms, draws=C.P3_DRAWS, seed=C.P3_SEED):
    """Resample whole farms within each stratum. Use the same draw for every ratio."""
    t = farms.sort_values(["stratum","farm"]).reset_index(drop=True)
    assert t.farm.is_unique and len(t) and draws>0
    rng = np.random.default_rng(seed)
    groups = [g.index.to_numpy() for _,g in t.groupby("stratum",sort=True)]
    index = np.concatenate([rng.choice(g, size=(draws,len(g)), replace=True) for g in groups], axis=1)
    weights = np.concatenate([np.full(len(g),len(t)/len(g)/len(groups)) for g in groups])
    # Equal stratum weights cancel in each ratio. Equal designs use raw totals.
    if len(set(map(len,groups))) == 1:
        weights[:] = 1
    result = []
    for name,num,den,scale in (
        ("flights","flights","matched",1),("cost","cost100","matched",C.COST_SCALE),
        ("completion","completion","scheduled",1),("greedy","disadvantage","available",1),
        ("proved_flights","optimal_flights","optimal",1),
        ("proved_cost","optimal_cost100","optimal",C.COST_SCALE)):
        u = t[num].to_numpy(dtype=float)*weights
        v = t[den].to_numpy(dtype=float)*weights
        top,base = u[index].sum(axis=1),v[index].sum(axis=1)
        good = base>0
        ratios = top[good]/base[good]/scale
        point = float(u.sum()/v.sum()/scale) if v.sum()>0 else np.nan
        low,high = (np.quantile(ratios,[C.P4_ALPHA,1-C.P4_ALPHA],method="linear")
                    if good.any() else (np.nan,np.nan))
        result.append(dict(metric=name,numerator=float(u.sum()/scale),denominator=float(v.sum()),
            estimate=point,low=float(low),high=float(high),undefined=int((~good).sum()),
            draws=draws,bootstrap_sd=float(ratios.std(ddof=1)) if len(ratios)>1 else np.nan))
    return pd.DataFrame(result)


def claims(table):
    t = table.set_index("metric")
    def passes(names):
        s = t.loc[names]
        ok = (s.denominator>0) & (s.low>C.P4_NULL) & (s.undefined/s.draws<=C.P3_UNDEFINED)
        return bool(ok.all())
    return {"joint_verified_savings":passes(["flights","cost"]),
            "joint_proved_subset_savings":passes(["proved_flights","proved_cost"])}


def analyse(records, order):
    """Main study entry point. Require the complete locked roster, including failed starts."""
    from study_design import schedule
    pd.testing.assert_frame_equal(order.reset_index(drop=True),schedule(),check_dtype=False)
    checked = prepare(records,order)
    pairs = comparisons(checked)
    farm_totals = endpoints(pairs)
    estimates = bootstrap(farm_totals)
    return pairs, farm_totals, estimates, claims(estimates)
