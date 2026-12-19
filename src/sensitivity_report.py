"""Paired comparisons on all service events. Keep the source release unchanged."""
from pathlib import Path
from io import BytesIO
import json
import os
import numpy as np
import pandas as pd
import config as C
from agent import save_text,digest
from study_freeze import sha
from sensitivity_engine import REPORTS, STAGE, PROTOCOL, TEST, COMMIT08, read, write_once, design

FIGURES=C.FIGURES/STAGE
LABELS=dict(original="Original", repeat="Repeat routes", unlimited="No dispatch cap", lower_fee="Lower fee")
KEYS=["farm","source"]
SCALE=C.COST_SCALE
LIMIT=C.MAX_NEW_FLIGHTS
FEE_CHANGE=int(round((max(C.DISPATCH_FEES)-min(C.DISPATCH_FEES))*SCALE))

def row(spec,source,event,name):
    if name=="unlimited":
        a,c=event["a"],event["c"]
    else:
        a=event["original"]["a"]
        c=event["repeat"] if name=="repeat" else event["original"]["c"]
    x=dict(scenario=name,farm=spec["farm"],stratum=spec["stratum"],source=source,
           affected=event["affected"],copies_used=len(event["copies_used"]) if name=="repeat" else None)
    for k,p in [("a",a),("other",c)]:
        solved=p["status"]=="optimal"
        x[k+"_status"]=p["status"]
        x[k+"_feasible"]=int(solved)
        x[k+"_flights"]=p["flights"]
        bill=p["cost100"]
        if solved and name=="lower_fee":
            bill-=FEE_CHANGE*p["flights"]
        x[k+"_cost100"]=bill
        assert (bill is not None)==solved==(p["flights"] is not None)
        if solved:
            assert bill>=0
    aok,bok=x["a_feasible"],x["other_feasible"]
    x.update(scheduled=1,both=aok*bok,a_only=aok*(1-bok),other_only=(1-aok)*bok,
             neither=(1-aok)*(1-bok),net=aok-bok)
    df=dc=None
    if x["both"]:
        df=x["other_flights"]-x["a_flights"]
        dc=x["other_cost100"]-x["a_cost100"]
        assert df>=0
    x.update(saved_flights=df,saved100=dc,
             fewer=int(df is not None and df>0),equal=int(df==0),tie=int(df==0 and dc==0),
             higher_cost=int(dc is not None and dc<0),lower_cost=int(dc is not None and dc>0))
    return x

def group(data,by):
    # A missing pair supplies no numerator or denominator to a savings ratio.
    cols=["scheduled","a_feasible","other_feasible","both","a_only","other_only","neither",
          "net","fewer","equal","tie","higher_cost","lower_cost"]
    frame=data.copy()
    for field in ("a_flights","other_flights","a_cost100","other_cost100"):
        k="matched_"+field
        frame[k]=frame[field].where(frame.both.eq(1),0).astype("int64")
        cols.append(k)
    for field in ("saved_flights","saved100"):
        frame[field]=frame[field].fillna(0).astype("int64")
        cols.append(field)
    g=frame.groupby(by,sort=False,as_index=False)[cols].sum()
    assert g.scheduled.eq(g.both+g.a_only+g.other_only+g.neither).all()
    assert g.both.eq(g.fewer+g.equal).all()
    assert g.saved_flights.eq(g.matched_other_flights-g.matched_a_flights).all()
    assert g.saved100.eq(g.matched_other_cost100-g.matched_a_cost100).all()
    g["extra_per_100"]=100*g.net/g.scheduled
    denom=g.both.where(g.both.gt(0))
    g["mean_flights_saved"]=g.saved_flights/denom
    g["mean_cost_saved"]=g.saved100/denom/SCALE
    return g

def intervals(farms):
    units=farms[["stratum","farm"]].drop_duplicates().sort_values(["stratum","farm"]).reset_index(drop=True)
    assert len(units)==C.P4_N and units.farm.is_unique
    groups=[g.index.to_numpy() for _,g in units.groupby("stratum")]
    assert len(groups)==len(C.P4_STRATA) and all(len(v)==C.P4_PER for v in groups)
    rng=np.random.default_rng(C.P3_SEED)
    idx=np.concatenate([rng.choice(v,size=(C.P3_DRAWS,len(v)),replace=True) for v in groups],axis=1)
    out=[]
    for name in LABELS:
        t=farms[farms.scenario.eq(name)].sort_values(["stratum","farm"]).reset_index(drop=True)
        assert t[["stratum","farm"]].equals(units)
        for metric,num,den,scale in (("flights","saved_flights","both",1),
                    ("cost","saved100","both",SCALE),("extra_per_100","net","scheduled",.01)):
            u,v=t[num].to_numpy(),t[den].to_numpy()
            top,bottom=u[idx].sum(axis=1),v[idx].sum(axis=1)
            good=bottom>0
            vals=top[good]/bottom[good]/scale
            point=u.sum()/v.sum()/scale if v.sum() else np.nan
            lo,hi=(np.quantile(vals,[C.P4_ALPHA,1-C.P4_ALPHA],method="linear") if len(vals) else (np.nan,np.nan))
            out.append(dict(scenario=name,metric=metric,denominator=v.sum(),farms=int((v>0).sum()),
                        estimate=point,low=lo,high=hi,draws=len(good),undefined=int((~good).sum())))
    return pd.DataFrame(out)

def profile(u):
    last=int(u[["a_flights","other_flights"]].max().max())
    lines=[]
    for k in range(last+1):
        a=u.a_flights.le(k)
        b=u.other_flights.le(k)
        both=a&b
        lines.append(dict(limit=k,scheduled=len(u),a=int(a.sum()),other=int(b.sum()),
               net=int(a.sum()-b.sum()),extra_per_100=100*(a.sum()-b.sum())/len(u),
               both=int(both.sum()),a_only=int((a&~b).sum()),other_only=int((b&~a).sum()),
               neither=int((~a&~b).sum()),net_on_unlimited_matches=int(((a.astype(int)-b.astype(int))*u.both).sum())))
    curve=pd.DataFrame(lines)
    assert curve.net_on_unlimited_matches.sum()==u.saved_flights.sum()
    return curve

def summarize(blocks):
    assert [b["spec"]["farm"] for b in blocks]==list(range(C.P4_N))
    pairs=pd.DataFrame([row(b["spec"],s,b["events"][s],name)
                 for name in LABELS for b in blocks for s in C.SERVICES])
    assert len(pairs)==len(LABELS)*len(C.SERVICES)*C.P4_N
    assert not pairs.duplicated(["scenario",*KEYS]).any()
    assert pairs.loc[pairs.both.eq(0),["saved_flights","saved100"]].isna().all().all()
    farms=group(pairs,["scenario","stratum","farm"])
    est=intervals(farms)
    old=pd.read_csv(C.P5_REPORTS/"estimates.csv").set_index("metric")
    for v in est[est.scenario.eq("original")].itertuples():
        prior=old.loc["completion" if v.metric=="extra_per_100" else v.metric]
        assert v.denominator==prior.denominator
        assert np.allclose([v.estimate,v.low,v.high],prior[["estimate","low","high"]].to_numpy()*
                   (100 if v.metric=="extra_per_100" else 1),atol=C.P4_ROUND_TOL,rtol=C.P4_ROUND_TOL)
    def pick(name):
        return pairs[pairs.scenario.eq(name)].set_index(KEYS).sort_index()
    base,rep,u,low=[pick(name) for name in LABELS]
    prior=pd.read_csv(C.REPORTS/"06_confirmation"/"fee_sensitivity.csv").set_index(KEYS).sort_index()
    fee=low[low.both.eq(1)]
    assert fee.index.equals(prior.index)
    for col,oldcol in (("saved100","reduced_saved100"),("a_cost100","reduced100_a"),
                       ("other_cost100","reduced100_c"),("saved_flights","saved_flights")):
        assert np.array_equal(fee[col].values,prior[oldcol].values)
    assert rep.other_feasible.ge(base.other_feasible).all()
    delta=pd.DataFrame(index=base.index)
    delta["was_feasible"]=base.other_feasible
    delta["now_feasible"]=rep.other_feasible
    delta["newly_feasible"]=rep.other_feasible-base.other_feasible
    delta["copies_used"]=rep.copies_used.astype(int)
    delta["old_flights"]=base.other_flights
    delta["new_flights"]=rep.other_flights
    delta["old100"]=base.other_cost100
    delta["new100"]=rep.other_cost100
    delta["cheaper_by100"]=delta.old100-delta.new100
    delta["strict_improvement"]=(delta.newly_feasible.eq(1)|delta.new_flights.lt(delta.old_flights)|
                                 (delta.new_flights.eq(delta.old_flights)&delta.cheaper_by100.gt(0)))
    assert delta.loc[delta.strict_improvement,"copies_used"].gt(0).all()
    budget=profile(u)
    two=budget.set_index("limit").loc[LIMIT]
    assert two.a==base.a_feasible.sum() and two.other==base.other_feasible.sum()
    return dict(unlimited_subsets=partition({"pairs":pairs}),pairs=pairs,farms=farms,comparisons=group(pairs,["scenario"]),
                affected=group(pairs[pairs.affected],["scenario"]),
                strata=group(pairs,["scenario","stratum"]),services=group(pairs,["scenario","source"]),
                intervals=est,budget=budget,repeat_changes=delta.reset_index(),
                adverse=pairs[pairs.higher_cost.eq(1)].copy())
def partition(tables):
    data=tables["pairs"]
    original=data[data.scenario.eq("original")].set_index(KEYS)
    un=data[data.scenario.eq("unlimited")].copy()
    un["subset"]=[("Both within two" if r.both else "REFLY only within two" if r.a_only
                    else "Comparator only within two" if r.other_only else "Neither within two")
                   for r in original.loc[un.set_index(KEYS).index].itertuples()]
    p=group(un,["subset"])
    shared=un[un.subset.eq("Both within two")]
    assert shared.both.eq(1).all()
    assert shared.saved_flights.sum()==original.saved_flights.sum()
    assert shared.saved100.sum()==original.saved100.sum()
    return p

def readable(tables):
    g=tables["comparisons"].set_index("scenario")
    ix=tables["intervals"].set_index(["scenario","metric"])
    b=tables["budget"]
    delta=tables["repeat_changes"]
    common=delta[delta.was_feasible.eq(1)]
    pairs=tables["pairs"]
    joint=pairs[pairs.scenario.eq("repeat") & pairs.both.eq(1)].merge(common,on=KEYS,validate="one_to_one")
    assert len(joint)==len(common)==g.loc["original","both"]
    lines=["# REFLY | Sensitivity to flight rules","",
      "The [protocol](../../docs/sensitivity_09.md) changes one assumption at a time. All comparisons reuse the same 432 processing-service withdrawals on 144 synthetic farms. Counts concern plans, with no execution failures or new deadline measurements.","",
      "## Plans and paired savings","",
      "The original comparator is reassign-and-refly. Savings are the comparator minus REFLY. Both policies must have a verified plan. Parentheses show descriptive 95% intervals using 10,000 paired whole-farm draws within strata.","",
      "| Rule | REFLY | Comparator | Both | REFLY only | Other only | Neither | Mean flights saved | Mean cost saved |",
      "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def band(k,m,digits):
        v=ix.loc[k,m]
        return f"{v.estimate:.{digits}f} ({v.low:.{digits}f} to {v.high:.{digits}f})"
    for k,title in LABELS.items():
        z=g.loc[k]
        lines.append(f"| {title} | {z.a_feasible:.0f} | {z.other_feasible:.0f} | {z.both:.0f} | "
           f"{z.a_only:.0f} | {z.other_only:.0f} | {z.neither:.0f} | {band(k,'flights',3)} | {band(k,'cost',2)} |")
    u=g.loc["unlimited"]
    two=b[b.limit.eq(LIMIT)].iloc[0]
    lines.extend(["","## Effect of the flight limit","",
        f"Under the original two-flight limit, REFLY supplied {two.net:.0f} additional plans. With no cap, the difference fell to {u.net:.0f}. Of the {u.both:.0f} shared uncapped cases, REFLY needed fewer flights in {u.fewer:.0f} and the same number in {u.equal:.0f}. It required {u.matched_a_flights:,.0f} flights against {u.matched_other_flights:,.0f}, saving {u.saved_flights:,.0f} flights and {u.saved100/SCALE:,.2f} cost units.","",
        "![Feasible plans as the flight limit changes](../../figures/09_sensitivity/flight_limits.png)","",
        "This descriptive curve thresholds the exact uncapped minimum on each original one-use catalogue. Every limit includes cases already valid. No budget was selected from this curve. For jointly feasible cases, summing the gap over integer budgets reproduces the total flight saving. A case feasible for only one policy is excluded from that identity.","",
        "Among the original matched cases, removing the cap leaves the optimum unchanged. Additional joint solutions change the mean. See [the uncapped results by original outcome](unlimited_subsets.csv).","",
        "## Repeating a paid route","",
        f"Buying a fresh copy made {int(delta.newly_feasible.sum())} additional withdrawal feasible. On the original {len(common)} shared cases, {int(common.cheaper_by100.gt(0).sum())} comparator prices fell. Their aggregate reduction was {common.cheaper_by100.sum()/SCALE:.2f} units. With a fixed set of cases, REFLY saved {joint.saved_flights.mean():.3f} flights and {joint.saved100.mean()/SCALE:.2f} units per case. The table above also includes newly feasible cases. Changes in the denominator affect the mean.","",
        "## Exceptions and scope",""])
    for z in delta[delta.newly_feasible.eq(1)].itertuples():
        lines.append(f"- Farm {z.farm}, {z.source}. A paid route copy brought reassign-and-refly within the two-flight allowance.")
    for z in pairs[pairs.scenario.eq("unlimited") & pairs.other_status.eq("impossible")].itertuples():
        lines.append(f"- Farm {z.farm}, {z.source}. At least one panel lacks a legal pair for reassign-and-refly even with no cap. It contributes no savings value.")
    for z in tables["adverse"].itertuples():
        lines.append(f"- Farm {z.farm}, {z.source}, {LABELS[z.scenario]}. REFLY cost {-z.saved100/SCALE:.2f} units more. The planned flight saving was {z.saved_flights:.0f}.")
    lines.extend(["","The unrestricted comparison still uses a finite catalogue. The advantage over reassign-and-refly measures the value of replay. The same-rights greedy result belongs to [the original planning study](../05_confirmation/summary.md). The [later price proof](../06_confirmation/supplementary_binary.csv) for one REFLY plan stays outside the timed window.","",
        "The lower fee replaces 20 with 4 per new flight. All costs are simulated. Files use integer hundredths in columns ending in 100. Blank event savings mean that a joint plan is absent. Aggregate sums use only the matched events.","",
        "[Event pairs](pairs.csv) · [Changes on repeat routes](repeat_changes.csv) · [Affected cases](affected.csv) · [All budgets](budget.csv) · [Farm totals](farms.csv) · [Intervals](intervals.csv) · [Plan evidence](plans.jsonl)",""])
    return "\n".join(lines)

def chart(tables):
    import matplotlib as mpl
    import matplotlib.pyplot as plt
    u=tables["budget"]
    x=u.limit.to_numpy()
    base=u[u.limit.eq(LIMIT)].iloc[0]
    blue,teal,rust,muted="#173854","#006F67","#B54B1D","#425A6D"
    with mpl.rc_context({"font.family":"DejaVu Sans","font.size":10,"pdf.fonttype":42}):
        fig,ax=plt.subplots(figsize=(10.4,4.65))
        fig.subplots_adjust(left=.082,right=.953,top=.72,bottom=.205)
        fig.text(.016,.922,"How many inspections can each policy restore?",color=blue,fontsize=16,weight="bold")
        fig.text(.016,.852,"432 service withdrawals   /   144 synthetic farms   /   Original one-use routes",color=muted,fontsize=10.5)
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
        ax.set(xlim=(-.22,max(x)+.28),ylim=(0,len(tables["pairs"])/len(LABELS)+20),
               xticks=x,yticks=[0,100,200,300,400,len(tables["pairs"])//len(LABELS)])
        ax.tick_params(length=0,pad=6,labelcolor=muted)
        ax.grid(axis="y",color="#DFE7EA",lw=.8)
        ax.axvspan(LIMIT-.2,LIMIT+.2,color="#E8EFF2",zorder=0)
        for y,name,color,sym in [(u.a,"REFLY",teal,"o"),(u.other,"Reassign-and-refly",rust,"s")]:
            ax.plot(x,y,marker=sym,ms=7,color=color,markeredgecolor="white",markeredgewidth=.9,lw=2.2,label=name)
        for val,col,offset in [(base.a,teal,12),(base.other,rust,-17)]:
            ax.annotate(str(int(val)),(LIMIT,val),xytext=(0,offset),textcoords="offset points",
                        ha="center",weight="bold",color=col,fontsize=11)
        ax.text(LIMIT+.17,(base.a+base.other)/2,f"+{int(base.net)}",weight="bold",color=blue,va="center",fontsize=11)
        ax.annotate(f"{int(u.a.iloc[-1])} vs {int(u.other.iloc[-1])}",(max(x),int(u.other.iloc[-1])),
                    xytext=(0,-28),textcoords="offset points",ha="right",weight="bold",color=blue,fontsize=10)
        ax.legend(loc="lower right",frameon=False,labelcolor=blue,fontsize=10.5)
        ax.set_xlabel("Maximum number of new flights",color=blue,labelpad=7)
        fig.text(.016,.017,"Each point counts plans at or below that limit. The shaded column marks the original two-flight rule.",color=muted,fontsize=9.8)
        result={}
        for ext in ("png","pdf"):
            buf=BytesIO()
            meta={"Software":"REFLY"} if ext=="png" else {"Creator":"REFLY","CreationDate":None,"ModDate":None}
            fig.savefig(buf,format=ext,dpi=210,metadata=meta,facecolor="white")
            result["flight_limits."+ext]=buf.getvalue()
        plt.close(fig)
    return result

def source_hashes():
    return {str(p.relative_to(C.REPO_DIR)):sha(p) for p in [TEST,Path(__file__)]}

def verify(record):
    idx=read(REPORTS/"checksums.json")
    assert idx["key"]==record["key"] and idx["analysis"]==source_hashes()
    assert idx["id"]==digest([idx["key"],idx["analysis"],idx["files"]])
    assert read(REPORTS/"manifest.json")==record
    must={"unlimited_subsets.csv","summary.md","plans.jsonl","manifest.json","intervals.csv","comparisons.csv","pairs.csv",
          "repeat_changes.csv","farms.csv","budget.csv","affected.csv","strata.csv","adverse.csv","services.csv"}
    paths={REPORTS/v for v in must}|{FIGURES/("flight_limits."+ext) for ext in ("png","pdf")}
    assert set(idx["files"])=={str(p.relative_to(C.REPO_DIR)) for p in paths}
    for rel,h in idx["files"].items():
        assert sha(C.REPO_DIR/rel)==h,rel
    return idx

def publish(record,blocks,tables,figures):
    assert record==design()
    assert len(blocks)==C.P4_N and len(tables["pairs"])==C.P4_N*len(C.SERVICES)*len(LABELS)
    REPORTS.mkdir(parents=True,exist_ok=True)
    FIGURES.mkdir(parents=True,exist_ok=True)
    docs={REPORTS/(k+".csv"):v.to_csv(index=False,lineterminator="\n",float_format="%.12g") for k,v in tables.items()}
    docs[REPORTS/"summary.md"]=readable(tables)
    docs[REPORTS/"manifest.json"]=json.dumps(record,indent=2)+"\n"
    docs[REPORTS/"plans.jsonl"]="".join(json.dumps(b,separators=(",",":"),allow_nan=False)+"\n" for b in blocks)
    index=REPORTS/"checksums.json"
    prior=read(index) if index.exists() else None
    if prior:
        assert prior["analysis"]==source_hashes() and prior["key"]==record["key"]
        assert prior["id"]==digest([prior["key"],prior["analysis"],prior["files"]])
    files={}
    for path in list(docs)+[FIGURES/k for k in figures]:
        rel=str(path.relative_to(C.REPO_DIR))
        if prior and path.exists():
            assert sha(path)==prior["files"][rel],rel
        if path in docs:
            write_once(path,docs[path])
        elif not path.exists():
            tmp=path.with_suffix(path.suffix+".tmp")
            tmp.write_bytes(figures[path.name])
            os.replace(tmp,path)
        elif not prior:
            assert path.read_bytes()==figures[path.name],rel
        files[rel]=sha(path)
    obj=dict(key=record["key"],analysis=source_hashes(),files=files)
    obj["id"]=digest([obj["key"],obj["analysis"],files])
    write_once(index,json.dumps(obj,indent=2)+"\n")
    assert verify(record)==obj
    return obj

def log_results(record,tables):
    check=verify(record)
    marker="<!-- sensitivity-"+record["key"]+" -->"
    old=C.DESIGN_LOG.read_text()
    if marker not in old:
        g=tables["comparisons"].set_index("scenario")
        a,b,u=g.loc["original"],g.loc["repeat"],g.loc["unlimited"]
        note=f"""## Sensitivity to the flight rules

{marker}

[Supplementary planning results](../reports/09_sensitivity/summary.md) reuse the service cases from the planning study. With two flights, full-price repeats changed the reassign-and-refly feasible count from {a.other_feasible:.0f} to {b.other_feasible:.0f}. On the original one-use catalogue without a cap, REFLY supported {u.a_feasible:.0f} cases against {u.other_feasible:.0f}. It saved {u.saved_flights:,.0f} flights across {u.both:.0f} common cases.

The two-flight limit matters for the number of feasible plans. Savings in flight count persisted when it was removed. The comparison changes access to replay. It does not identify an algorithmic gain over greedy. The original timed findings remain unchanged.
"""
        save_text(C.DESIGN_LOG,old.rstrip()+"\n\n"+note)
    assert C.DESIGN_LOG.read_text().count(marker)==1
