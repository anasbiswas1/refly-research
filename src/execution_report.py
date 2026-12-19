"""Paired execution outcomes. Keep scenarios separate and resample intact farms."""
import numpy as np
import pandas as pd
import config as C

SCENARIOS = ("independent","outage","occluder","registry")
METHODS = ("a","b","c","d")
KEYS = ["scenario","stratum","farm","source","stream"]
STOPS = ("complete","start_failure","empty_panel","over_budget","greedy_refusal","action_limit")


def _checked(rows):
    df = pd.DataFrame(rows).copy()
    assert not df.duplicated(KEYS+["method"]).any()
    assert df[KEYS+["method","status"]].notna().all().all()
    for col,values in (("scenario",SCENARIOS),("method",METHODS),("source",C.SERVICES),
                       ("stream",range(C.P4_STRESS_REPLICATES)),("stratum",range(len(C.P4_STRATA)))):
        assert set(df[col]) == set(values), col
    assert df.groupby("farm").stratum.nunique().eq(1).all()
    assert df.farm.nunique()==C.P4_STRESS_N
    assert df.groupby("stratum").farm.nunique().eq(C.P4_STRESS_N//len(C.P4_STRATA)).all()
    expected = C.P4_STRESS_N*len(C.SERVICES)*C.P4_STRESS_REPLICATES*len(SCENARIOS)*len(METHODS)
    assert len(df)==expected
    for col in ("complete","changed"):
        assert pd.api.types.is_bool_dtype(df[col]) and df[col].notna().all()
    assert df.status.isin(STOPS).all() and df.complete.eq(df.status.eq("complete")).all()
    for col in ("flights","processing","failed_trips","failed_processing","cost100","replans"):
        v = pd.to_numeric(df[col],errors="raise")
        assert np.isfinite(v).all() and v.ge(0).all() and v.mod(1).eq(0).all()
        df[col] = v.astype("int64")
    assert df.flights.le(C.MAX_NEW_FLIGHTS).all()
    assert df.failed_trips.le(df.flights).all() and df.failed_processing.le(df.processing).all()
    for stop in STOPS[1:]:
        df[stop] = df.status.eq(stop)
    assert df.groupby(KEYS).start_failure.nunique().eq(1).all()
    assert df.loc[df.start_failure,["flights","processing","cost100"]].eq(0).all().all()
    assert df.loc[~df.start_failure,"affected"].isin([False,True]).all()
    assert df.groupby(KEYS).affected.nunique(dropna=False).eq(1).all()
    df["initial_loss"] = df.affected.eq(True) & ~df.start_failure
    df["any_failed_action"] = (df.failed_trips+df.failed_processing).gt(0)
    df["no_action"] = (df.flights+df.processing).eq(0)
    df["complete_no_action"] = df.complete & df.no_action
    df["complete_after_failure"] = df.complete & df.any_failed_action
    df["complete_no_failure"] = df.complete & ~df.any_failed_action
    df["incomplete"] = ~df.complete
    df["spent_on_incomplete100"] = df.cost100.where(df.incomplete,0)
    df["trips_on_incomplete"] = df.flights.where(df.incomplete,0)
    return df.sort_values(KEYS+["method"]).reset_index(drop=True)


def _counts(df,keys):
    fields = [*STOPS,"initial_loss","incomplete","any_failed_action","complete_after_failure",
              "complete_no_failure","complete_no_action","flights","processing","failed_trips",
              "failed_processing","cost100","spent_on_incomplete100","trips_on_incomplete","replans"]
    out = df.groupby(keys,as_index=False).agg(scheduled=("farm","size"),farms=("farm","nunique"),
              **{k:(k,"sum") for k in fields})
    assert out[list(STOPS)].sum(axis=1).eq(out.scheduled).all()
    assert (out.complete_after_failure+out.complete_no_failure).eq(out.complete).all()
    out["completion_rate"] = out.complete/out.scheduled
    out["mean_flights_attempted"] = out.flights/out.scheduled
    out["mean_cost_charged"] = out.cost100/C.COST_SCALE/out.scheduled
    out["mean_incomplete_cost"] = out.spent_on_incomplete100/C.COST_SCALE/out.incomplete.where(out.incomplete.gt(0))
    return out


def _pair_rows(df):
    indexed = {k:g.set_index(KEYS) for k,g in df.groupby("method")}
    a = indexed["a"]
    rows = []
    for right in ("c","b","d"):
        b = indexed[right]
        assert a.index.equals(b.index)
        both = a.complete & b.complete
        z = pd.DataFrame(index=a.index)
        z["right"] = right
        z["a_status"], z["right_status"] = a.status,b.status
        z["a_changed"], z["right_changed"] = a.changed,b.changed
        z["both"] = both
        z["only_a"] = a.complete & ~b.complete
        z["only_right"] = ~a.complete & b.complete
        z["neither"] = ~a.complete & ~b.complete
        z["net_completions"] = z.only_a.astype(int)-z.only_right.astype(int)
        z["flights_saved"] = (b.flights-a.flights).where(both)
        z["cost100_saved"] = (b.cost100-a.cost100).where(both)
        z["more_flights_a"] = z.flights_saved.lt(0)
        z["more_cost_a"] = z.cost100_saved.lt(0)
        z["equal_flights"] = z.flights_saved.eq(0)
        z["tie"] = z.equal_flights & z.cost100_saved.eq(0)
        z["changed_discordant"] = a.changed.ne(b.changed)
        rows.append(z.reset_index())
    return pd.concat(rows,ignore_index=True)


def _totals(pairs,keys):
    fields = ["both","only_a","only_right","neither","net_completions","flights_saved",
              "cost100_saved","more_flights_a","more_cost_a","equal_flights","tie","changed_discordant"]
    out = pairs.groupby(keys,as_index=False).agg(scheduled=("stream","size"),
                       **{k:(k,"sum") for k in fields})
    assert out[["both","only_a","only_right","neither"]].sum(axis=1).eq(out.scheduled).all()
    out["extra_per_100"] = 100*out.net_completions/out.scheduled
    out.loc[out.both.eq(0),["flights_saved","cost100_saved"]] = np.nan
    out["mean_flights_saved"] = out.flights_saved/out.both.where(out.both.gt(0))
    out["mean_cost_saved"] = out.cost100_saved/C.COST_SCALE/out.both.where(out.both.gt(0))
    return out


def _intervals(farms):
    base = farms[["stratum","farm"]].drop_duplicates().sort_values(["stratum","farm"]).reset_index(drop=True)
    rng = np.random.default_rng(C.P3_SEED)
    n = C.P3_DRAWS
    blocks = [rng.choice(g.index.to_numpy(),size=(n,len(g)),replace=True) for _,g in base.groupby("stratum")]
    idx = np.concatenate(blocks,axis=1)
    out = []
    for (scenario,right),group in farms.groupby(["scenario","right"]):
        g = group.sort_values(["stratum","farm"]).reset_index(drop=True)
        assert g[["stratum","farm"]].equals(base)
        for metric,num,den,scale in (("extra_per_100","net_completions","scheduled",100),
                                     ("flights_saved","flights_saved","both",1),
                                     ("cost_saved","cost100_saved","both",1/C.COST_SCALE)):
            # A farm with no shared completion contributes empty sums to a pooled ratio.
            u,v = g[num].fillna(0).to_numpy(),g[den].to_numpy()
            top,bottom = u[idx].sum(axis=1),v[idx].sum(axis=1)
            good = bottom>0
            ratios = scale*top[good]/bottom[good]
            lo,hi = (np.quantile(ratios,[C.P4_ALPHA,1-C.P4_ALPHA],method="linear")
                     if len(ratios) else (np.nan,np.nan))
            out.append(dict(scenario=scenario,right=right,metric=metric,denominator=int(v.sum()),
               contributing_farms=int((v>0).sum()),estimate=scale*u.sum()/v.sum() if v.sum() else np.nan,
               low=lo,high=hi,undefined=int((~good).sum()),draws=n))
    return pd.DataFrame(out)


def _summary(tables):
    counts = tables["method_counts"].set_index(["scenario","method"])
    est = tables["estimates"].set_index(["scenario","right","metric"])
    contrast = tables["contrasts"].set_index(["scenario","right"])
    lines = ["# REFLY | Execution stress", "",
        f"Each scenario uses the same {C.P4_STRESS_N} synthetic farms. Each farm contributes "
        f"{len(C.SERVICES)} service withdrawals with {C.P4_STRESS_REPLICATES} paired outcome streams each. "
        "Each policy pays for all attempted flights and processing jobs, including failures. "
        "These simulation results remain separate from the two-second planning study.", "",
        "## Verified completions and charges", "",
        "Charged cost is the mean across scheduled episodes. Early refusals can reduce spending. "
        "The no-failure count includes completions requiring no actions.", "",
        "| Scenario | Method | Complete / scheduled | No failures | After failures | No actions needed | Mean charge |",
        "|---|---|---|---|---|---|---|"]
    labels = dict(a="REFLY",b="Nominal replay",c="Reassign and refly",d="Trip-aware greedy")
    for sc in SCENARIOS:
        for m in METHODS:
            r = counts.loc[(sc,m)]
            lines.append(f"| {sc} | {labels[m]} | {r.complete:.0f} / {r.scheduled:.0f} | "
                         f"{r.complete_no_failure:.0f} | {r.complete_after_failure:.0f} | "
                         f"{r.complete_no_action:.0f} | {r.mean_cost_charged:.2f} |")
    lines += ["","## Paired comparisons","",
        "Extra completions per 100 are REFLY minus the comparator across all scheduled episodes. "
        "Savings are comparator minus REFLY among shared completions only. Negative values favour the comparator. "
        "Both flight attempts and costs include failed actions.", "",
        "| Scenario | Comparator | Both | REFLY only | Other only | Neither | Extra per 100 | Flights saved | Cost saved |",
        "|---|---|---|---|---|---|---|---|---|"]
    for sc in SCENARIOS:
        for m in ("c","b","d"):
            r = contrast.loc[(sc,m)]
            def interval(k):
                t = est.loc[(sc,m,k)]
                if not t.denominator:
                    return "undefined"
                return f"{t.estimate:.3f} ({t.low:.3f} to {t.high:.3f})"
            lines.append(f"| {sc} | {labels[m]} | {r.both:.0f} | {r.only_a:.0f} | {r.only_right:.0f} | "
                         f"{r.neither:.0f} | {interval('extra_per_100')} | {interval('flights_saved')} | {interval('cost_saved')} |")
    lines += ["", f"Descriptive 95% intervals use {C.P3_DRAWS:,} paired whole-farm bootstrap draws within strata. "
        "Every selected farm retains all sources, streams and methods. Each draw recomputes the ratio of totals. "
        "See estimates.csv for denominators, contributing farms and omitted zero-denominator draws.", "",
        "## Registry exposure", "",
        "Different stopping times can change whether a policy encounters the second registry event. "
        "The full scheduled comparison includes these differences. Counts by exposure are descriptive.", ""]
    for m in METHODS:
        g = tables["registry_exposure"]
        n = g.loc[g.method.eq(m)&g.changed,"scheduled"].sum()
        lines.append(f"- {labels[m]} encountered the change in {n} episodes.")
    lines += ["", "See method_counts.csv for unsuccessful spending, action failures and stop reasons. "
              "Costs ending in 100 are integer hundredths. A blank savings value has no matched denominator.", ""]
    return "\n".join(lines)


def summarize(rows):
    df = _checked(rows)
    pairs = _pair_rows(df)
    farms = _totals(pairs,["scenario","right","stratum","farm"])
    tables = dict(method_counts=_counts(df,["scenario","method"]),
        registry_exposure=_counts(df[df.scenario.eq("registry")],["method","changed"]),
        contrasts=_totals(pairs,["scenario","right"]), pairs=pairs, farm_totals=farms,
        estimates=_intervals(farms))
    return tables,_summary(tables)
