"""Paired development summaries. Blank values stand for undefined comparisons."""
import json
from statistics import mean
from collections import Counter
import pandas as pd
import config as C
from agent import save_text

def avg(values):
    return mean(values) if values else None


def budgets(row):
    return C.MAX_NEW_FLIGHTS + 1 - row["flights"] if row["verified"] else 0


def paired(events, p, q, extended=False):
    prefix = "extended_" if extended else ""
    f, cost = prefix+"flights", prefix+"cost100"
    both, only_p, only_q, neither = [], 0, 0, 0
    for event in events:
        x,y = event[p],event[q]
        if x[f] is not None and y[f] is not None:
            both.append((x,y))
        elif x[f] is not None:
            only_p += 1
        elif y[f] is not None:
            only_q += 1
        else:
            neither += 1
    diff = [y[f]-x[f] for x,y in both]
    savings = [(y[cost]-x[cost])/C.COST_SCALE for x,y in both]
    row = dict(policy=p, comparator=q, events=len(events), matched=len(both),
        policy_only=only_p, comparator_only=only_q, neither=neither,
        mean_flights=avg([x[f] for x,y in both]), mean_comparator_flights=avg([y[f] for x,y in both]),
        mean_flights_saved=avg(diff), sum_flights_saved=sum(diff) if diff else None,
        mean_cost=avg([x[cost]/C.COST_SCALE for x,y in both]),
        mean_comparator_cost=avg([y[cost]/C.COST_SCALE for x,y in both]),
        mean_cost_saved=avg(savings), sum_cost_saved=sum(savings) if savings else None,
        fewer=sum(n>0 for n in diff), more=sum(n<0 for n in diff),
        cheaper=sum(n>0 for n in savings), costlier=sum(n<0 for n in savings))
    if not extended:
        gains = [budgets(e[p])-budgets(e[q]) for e in events]
        row.update(mean_extra_budgets=avg(gains), sum_extra_budgets=sum(gains),
                   farms_with_gain=len({e[p]["farm"] for e,g in zip(events,gains) if g>0}))
    return row


def tabulate(records):
    cases = {}
    for r in records:
        group = cases.setdefault((r["farm"], r["source"]), {})
        assert r["policy"] not in group
        group[r["policy"]] = r
    assert set(cases) == {(i,s) for i in range(C.DEV_FARMS) for s in C.CAMERAS + C.SERVICES}
    assert all(set(e) == set(C.POLICIES) for e in cases.values())
    tables = {k:[] for k in C.TABLES}
    for r in records:
        row = {k:(json.dumps(v, separators=(",",":")) if isinstance(v, (list,dict)) else v)
               for k,v in r.items() if not k.startswith("extended_")}
        row["cost_units"] = r["cost100"]/C.COST_SCALE if r["verified"] else None
        row["coverage_budgets"] = budgets(r)
        tables["decisions"].append(row)
        if not r["verified"]:
            tables["extensions"].append({k:json.dumps(v) if isinstance(v,list) else v
                for k,v in r.items() if k in ("farm","source","cause","policy","status") or k.startswith("extended_")})
    for cause in C.CAUSES:
        events = [e for e in cases.values() if e["a"]["cause"] == cause]
        for p in C.POLICIES:
            rows = [e[p] for e in events]
            counts = Counter(r["flights"] for r in rows)
            status = Counter(r["status"] for r in rows)
            solved = [r for r in rows if r["verified"]]
            tables["counts"].append(dict(cause=cause,policy=p,label=C.POLICIES[p],n=len(rows),
                zero=counts[0],one=counts[1],two=counts[2],above_two_proved=status["more than two required"],
                impossible=status["catalogue infeasible"],greedy_refusal=status["greedy refusal"],
                above_two_in_separate_run=sum(r["extended_flights"] is not None and
                    r["extended_flights"] > C.MAX_NEW_FLIGHTS for r in rows),
                no_plan=counts[None],solved=len(solved),mean_flights_solved=avg([r["flights"] for r in solved]),
                mean_cost_solved=avg([r["cost100"]/C.COST_SCALE for r in solved]),
                total_cost_solved=sum(r["cost100"] for r in solved)/C.COST_SCALE))
        for p,q in [("a","c"),("b","c"),("d","c"),("a","b"),("a","d")]:
            tables["savings"].append(dict(cause=cause,**paired(events,p,q)))
            if "d" not in (p,q):
                tables["extended_savings"].append(dict(cause=cause,**paired(events,p,q,True)))
        for i in range(C.DEV_FARMS):
            local=[e for e in events if e["a"]["farm"] == i]
            tables["farms"].append(dict(cause=cause, farm=i, **paired(local,"a","c")))
        matched = [(e["a"],e["d"]) for e in events if e["a"]["verified"] and e["d"]["verified"]]
        same = [(a,d) for a,d in matched if a["flights"]==d["flights"]]
        eligible = sum(e["a"]["verified"] for e in events)
        wrong = sum(e["a"]["verified"] and not e["d"]["verified"] for e in events)
        more = sum(d["flights"]>a["flights"] for a,d in matched)
        tables["greedy"].append(dict(cause=cause,n=len(events),exact_solved=eligible,both_solved=len(matched),
            more_flights=more,wrong_refusal=wrong,more_or_wrong=more+wrong,share_of_solvable=(more+wrong)/eligible,
            neither_solved=len(events)-eligible,equal_flights=len(same),
            higher_cost_same_flights=sum(d["cost100"]>a["cost100"] for a,d in same),
            mean_cost_saved_same_flights=avg([(d["cost100"]-a["cost100"])/C.COST_SCALE for a,d in same])))
        for e in events:
            a,b,c,d=(e[p] for p in "abcd")
            tables["mechanism"].append(dict(cause=cause,farm=a["farm"],source=a["source"],
                a_flights=a["flights"],b_flights=b["flights"],c_flights=c["flights"],d_flights=d["flights"],
                historic_jobs_a=a.get("historic"),nominal_jobs_a=a.get("nominal"),
                historic_budget_gain=budgets(a)-budgets(b), nominal_budget_gain=budgets(b)-budgets(c),
                gain_a_c=budgets(a)-budgets(c),
                greedy_missed=a["verified"] and not d["verified"],
                greedy_more=d["verified"] and d["flights"]>a["flights"]))
    return {k:pd.DataFrame(rows) for k,rows in tables.items()}


def decision(tables):
    df = tables["savings"]
    pair = df[(df.policy=="a") & (df.comparator=="c")].set_index("cause")
    s,c = pair.loc["service"],pair.loc["camera"]
    focus = (s.mean_flights_saved > c.mean_flights_saved and
             s.mean_extra_budgets > c.mean_extra_budgets and s.farms_with_gain >= 2)
    return "service" if focus else "both"


def write_reports(tables):
    for name, frame in tables.items():
        save_text(C.TABLES[name], frame.to_csv(index=False,float_format="%.10g"))


def with_repeats(tables, records, repeats):
    """Keep the four primary policies unchanged. Tag the altered catalogue separately."""
    groups={}
    for r in records:
        groups.setdefault((r["farm"], r["source"]),{})[r["policy"]] = r
    for r in repeats:
        e = groups[r["farm"],r["source"]]
        assert "repeat" not in e
        e["repeat"] = r
    assert all("repeat" in e for e in groups.values())
    sensitivity=[]
    for cause in C.CAUSES:
        subset = [e for e in groups.values() if e["a"]["cause"]==cause]
        sensitivity.append(dict(cause=cause,scope="two flights with repeat routes",**paired(subset,"a","repeat")))
    extra = tables["extended_savings"].copy()
    extra["scope"] = "dispatch limit removed"
    tables["extended_savings"] = pd.concat([extra,pd.DataFrame(sensitivity)],ignore_index=True)
    detail=pd.DataFrame([dict(farm=r["farm"],source=r["source"],c_repeat_status=r["status"],
                          c_repeat_flights=r["flights"],c_repeat_cost100=r["cost100"],
                          repeats_selected=r.get("repeat_trips"),repeat_jobs=json.dumps(r["new_jobs"]))
                         for r in repeats])
    tables["mechanism"] = tables["mechanism"].merge(detail, on=["farm","source"], how="left",validate="one_to_one")
    return tables
