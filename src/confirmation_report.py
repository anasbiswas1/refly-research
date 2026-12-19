"""Summarise the locked analysis on complete, validated deadline snapshots."""
import numpy as np
import pandas as pd
import config as C
import study_analysis


def _ratio(n, d):
    return n / d.where(d.gt(0))


def _contrast(pairs, factors=()):
    keys = ["cause", "left", "right", *factors]
    data = pairs.assign(
        proved_cost=pairs.cost_saved.where(pairs.joint_cost_proof),
        proved_flights=pairs.flights_saved.where(pairs.joint_cost_proof),
        equal_cost=pairs.cost_saved.where(pairs.equal_flights),
        tie=pairs.equal_flights & pairs.cost100_saved.eq(0),
        right_proof_faster=pairs.proof_delta_s.lt(0),
        right_plan_faster=pairs.first_delta_s.lt(0))
    counts = ["start_failed", "available", "matched", "only_left", "only_right", "neither",
              "both_decided", "joint_cost_proof", "equal_flights", "tie", "extra_flights",
              "heuristic_refusal", "timeout_no_plan", "no_plan", "disadvantage",
              "adverse_cost", "adverse_flights", "left_censored", "right_censored",
              "right_proof_faster", "right_plan_faster"]
    out = data.groupby(keys, as_index=False).agg(
        scheduled=("farm", "size"), farms=("farm", "nunique"),
        **{col: (col, "sum") for col in counts},
        mean_flights_saved=("flights_saved", "mean"), mean_cost_saved=("cost_saved", "mean"),
        mean_proved_flights_saved=("proved_flights", "mean"), mean_proved_cost_saved=("proved_cost", "mean"),
        mean_equal_flight_cost_saved=("equal_cost", "mean"), budget_gain=("budget_gain", "sum"),
        mean_first_delta_s=("first_delta_s", "mean"), mean_proof_delta_s=("proof_delta_s", "mean"))
    assert (out.matched + out.only_left + out.only_right + out.neither == out.scheduled).all()
    out["net_repairs_per_100"] = 100 * _ratio(out.only_left - out.only_right, out.scheduled)
    out["disadvantage_rate"] = _ratio(out.disadvantage, out.available)
    out["matched_open"] = out.matched - out.joint_cost_proof
    return out


def _methods(df):
    greedy = df.method.isin(["d", "multi"])
    data = df.assign(
        f0=df.flights.eq(0), f1=df.flights.eq(1), f2=df.flights.eq(2),
        optimal=df.status.eq("optimal"), refused=df.status.eq("refused"),
        impossible=df.refusal_reason.eq("empty panel"),
        beyond_two=df.refusal_reason.eq("two flights insufficient"),
        greedy_refusal=df.status.eq("greedy refusal"),
        open_price=df.solved & ~df.proved & ~greedy, timeout_no_plan=df.censored & ~df.solved,
        unresolved_no_plan=df.status.isin(["open","censored"]),
        total_cost=df.cost100 / C.COST_SCALE)
    fields = ["start_failed", "solved", "proved", "optimal", "f0", "f1", "f2", "refused",
              "impossible", "beyond_two", "greedy_refusal", "censored", "open_price",
              "timeout_no_plan", "unresolved_no_plan"]
    counts = data.groupby(["cause","method"], as_index=False).agg(
        scheduled=("farm","size"), **{k:(k,"sum") for k in fields},
        mean_verified_flights=("flights","mean"), mean_verified_cost=("total_cost","mean"))
    assert (counts.solved == counts.f0 + counts.f1 + counts.f2).all()
    assert (counts.start_failed + counts.solved + counts.refused + counts.greedy_refusal
            + counts.unresolved_no_plan == counts.scheduled).all()
    times = []
    for keys in (["cause","method"], ["cause","method","size"]):
        g = data.groupby(keys, as_index=False).agg(
            scheduled=("uid","size"), invalid_starts=("start_failed","sum"),
            plans=("solved","sum"), proofs=("proved","sum"), censored=("censored","sum"),
            median_first_s=("first_s","median"), median_proof_s=("proof_s","median"),
            median_capped_s=("capped_s","median"), p90_capped_s=("capped_s",lambda s:s.quantile(.9)))
        g["starts"] = g.scheduled - g.invalid_starts
        g["plan_rate"] = _ratio(g.plans,g.starts)
        g["proof_rate"] = _ratio(g.proofs,g.starts)
        if "size" not in g:
            g["size"] = "all"
        times.append(g)
    return counts, pd.concat(times, ignore_index=True)


def _summary(contrasts, estimates, claims):
    def fmt(x):
        return f"{x:.4f}" if pd.notna(x) else "undefined"
    index = contrasts[contrasts.left.eq("a")].set_index(["cause","right","cohort"])
    text = ["# REFLY | Paired recovery results", "",
            f"{C.P4_N} synthetic farms, {C.P4_SECONDS} seconds per method. Each result describes a verified plan or its absence at the deadline. No flight was executed.",
            "", "## REFLY versus reassign-and-refly", "",
            "Signed differences are comparator minus REFLY for jointly verified plans. Prices use synthetic units. All scheduled events contribute to the completion difference.", ""]
    for cause in ("service","camera"):
        r = index.loc[(cause,"c","scheduled"),:]
        text += [f"### {cause.capitalize()} withdrawals", "",
            f"Of {r.scheduled} scheduled events, {r.matched} had plans from both policies, {r.only_left} from REFLY alone and {r.only_right} from reassign-and-refly alone. Neither returned a plan on {r.neither}, including {r.start_failed} invalid starts. The net difference was {fmt(r.net_repairs_per_100)} verified repairs per 100 events.",
            "", f"Mean signed differences were {fmt(r.mean_flights_saved)} flights and {fmt(r.mean_cost_saved)} cost units. Both prices were proved on {r.joint_cost_proof} matches. REFLY cost more on {r.adverse_cost} matches and used more flights on {r.adverse_flights}.", ""]
    text += ["## Service estimates", "",
        "Intervals use paired whole-farm resampling within strata. Completion and greedy disadvantage use proportions. Proved estimates cover jointly optimal plans only.", "",
        "| Measure | Denominator | Estimate | 95% interval | Undefined draws |",
        "|---|---:|---:|---:|---:|"]
    for r in estimates.itertuples():
        text.append(f"| {r.metric} | {r.denominator:g} | {fmt(r.estimate)} | {fmt(r.low)} to {fmt(r.high)} | {r.undefined}/{r.draws} |")
    def decision(key):
        return "passed" if claims[key] else "did not pass"
    text += ["", f"The joint savings rule {decision('joint_verified_savings')} for verified plans. Within the jointly proved subset alone, it {decision('joint_proved_subset_savings')}. This rule requires both lower bounds above zero and at most 1% undefined draws per endpoint. The comparison with reassign-and-refly measures access to replay. The comparison with greedy addresses planning quality.", "",
        "## Greedy rivals after service withdrawal", ""]
    for method,label in (("d","Trip-aware greedy"),("multi","Three-start greedy")):
        r = index.loc[("service",method,"scheduled"),:]
        text += [f"{label} used more flights on {r.extra_flights} of the {r.available} REFLY successes. It returned no plan on {r.no_plan} of those successes, including {r.heuristic_refusal} explicit greedy refusals and {r.timeout_no_plan} deadline expiries. The mean signed cost difference was {fmt(r.mean_cost_saved)} across {r.matched} matches and {fmt(r.mean_equal_flight_cost_saved)} on {r.equal_flights} equal-flight matches.", ""]
    text += ["## Reading the tables", "",
        "Use contrasts.csv for the full population and the nonempty subsets of valid starts, already valid withdrawals and coverage losses. Use method_counts.csv for outcomes by method. See refusals.csv for explicit refusals and unresolved.csv for start failures, unfinished searches and open prices. Right minus left gives signed savings and timing differences. Positive budget gains indicate more supported flight budgets on the left.",
        "", "Timing medians for first plans and proofs condition on the recorded milestone. Capped times include censored starts. Use pairs.csv for paired outcomes, examples.csv for ties and adverse outcomes and open_prices.csv for open prices under exact methods. Values ending in 100 are integer hundredths. A blank cost or time is unavailable.", ""]
    return "\n".join(text)


def summarize(records, order):
    pairs, farms, estimates, claims = study_analysis.analyse(records, order)
    factors = order[["farm","retention","assignment"]].drop_duplicates()
    pairs = pairs.merge(factors,on="farm",validate="many_to_one")
    pairs["cost_saved"] = pairs.cost100_saved / C.COST_SCALE
    farms["mean_flights_saved"] = _ratio(farms.flights, farms.matched)
    farms["mean_cost_saved"] = _ratio(farms.cost100, farms.matched) / C.COST_SCALE
    valid = ~pairs.start_failed
    cohorts = {"scheduled":pairs, "valid_starts":pairs[valid],
               "affected":pairs[valid & pairs.affected.eq(True)],
               "already_valid":pairs[valid & pairs.affected.eq(False)]}
    contrasts = pd.concat([_contrast(rows).assign(cohort=k) for k,rows in cohorts.items()
                           if len(rows)],ignore_index=True)
    df = records.copy()
    df["cause"] = np.where(df.source.isin(C.SERVICES),"service","camera")
    for name in ("flights","cost100","first_s","proof_s","capped_s"):
        df[name] = pd.to_numeric(df[name],errors="raise")
    counts,timing = _methods(df)
    details = ["uid","farm","source","cause","method","start_failed","status","censored",
               "refusal_reason","flights","cost100","lower100","upper100","first_s","proof_s","capped_s"]
    exact = ~df.method.isin(["d","multi"])
    opened = df.solved & ~df.proved & exact
    ties = pairs.equal_flights & pairs.cost100_saved.eq(0)
    examples = pairs.loc[ties | pairs.adverse_flights | pairs.adverse_cost | pairs.only_right].copy()
    examples["tie"] = ties.loc[examples.index]
    tables = dict(pairs=pairs, farms=farms, estimates=estimates, contrasts=contrasts,
        strata=_contrast(pairs, ["stratum","size","retention","assignment"]),
        sources=_contrast(pairs, ["source"]), method_counts=counts, timing=timing,
        open_prices=df.loc[opened,details],
        refusals=df.loc[df.status.isin(["refused","greedy refusal"]),details],
        unresolved=df.loc[opened | df.status.isin(["open","censored","start failure"]),details],
        examples=examples)
    return tables, claims, _summary(contrasts, estimates, claims)
