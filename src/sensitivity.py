"""Full-price route copies and one-use recovery with no dispatch limit."""
from copy import deepcopy
from collections import defaultdict
import warnings
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
from retry_methods import compile_remaining
from compile import undominated
import numpy as np
import config as C
from agent import lost_jobs
from baselines import blocked_for
from pilot_scene import independent_visibility, verify_plan
from retry_methods import search
from repair import mask

def expanded(sc, paid):
    """Append one new trip per paid trip and recreate all of its children."""
    out = deepcopy(sc)
    copied, originals = [], {}
    for t,old in enumerate(sc["trips"]):
        if not (paid >> old["job"]) & 1:
            continue
        parent, trip = len(out["jobs"]), len(out["trips"])
        originals[parent] = old["job"]
        out["trips"].append(dict(old, uid="repeat/"+old["uid"], job=parent))
        out["jobs"].append(dict(sc["jobs"][old["job"]], trip=trip))
        for i,r in enumerate(sc["raws"]):
            if r["kind"]!="new" or r["trip"]!=t:
                continue
            rid = len(out["raws"])
            copied.append(i)
            out["raws"].append(dict(r,uid="repeat/"+r["uid"],trip=trip))
            products = []
            for svc,(father,child) in sc["products"][i]:
                assert father==old["job"]
                products.append((svc,(parent,len(out["jobs"]))))
                out["jobs"].append(dict(sc["jobs"][child],parent=parent,raw=rid))
            out["products"].append(products)
    for name in ("vis","pos"):
        out[name] = np.concatenate([sc[name],sc[name][copied]],axis=0)
    out["check_vis"] = independent_visibility(out)
    assert np.array_equal(out["check_vis"],out["vis"])
    assert len(copied)==sum(len(t["shots"]) for t in out["trips"][len(sc["trips"]):])
    assert out["jobs"][:len(sc["jobs"])]==sc["jobs"]
    for field in ("trips","raws"):
        assert len(set(x["uid"] for x in out[field]))==len(out[field])
    return out,originals

def state(sc,paid,f,policy):
    revoked = lost_jobs(sc,f)
    return paid & ~revoked, blocked_for(sc,paid,revoked,policy)

def repeat_raw(alt,paid,f):
    notes = []
    search(alt,paid,f,"c",lambda kind,value: notes.append((kind,value)))
    assert notes[-1][0]=="proof"
    return dict(notes[-1][1],plan=next((v for k,v in reversed(notes) if k=="valid"),None))

def panels(sc,paid,f,policy):
    K,B = state(sc,paid,f,policy)
    P = compile_remaining(sc,f,K,B)
    rows = tuple(sorted({tuple(undominated(tuple(j for j in bundle if not (K>>j)&1)
                                           for bundle in row)) for row in P["rows"]}))
    assert all(row and all(b and not mask(b)&(K|B) for b in row) for row in rows)
    return rows,sorted(map(int,P["impossible"]))

def projected(rows,trips):
    groups = {tuple(undominated(tuple(j for j in b if j in trips) for b in row)) for row in rows}
    groups.discard(((),))
    return tuple(sorted(groups))

def optimize(rows,trips,cost,fixed=None,seconds=C.EXTENDED_SECONDS):
    """Choose jobs once. A panel splits one unit among admissible witnesses.
    For each job, the total weight using it on this panel cannot exceed its switch.
    Binary job switches therefore enforce at least one complete witness per panel.
    """
    if not rows:
        assert fixed in (None,0)
        return dict(value=0,jobs=[],bound=0.0,gap=0.0,nodes=0)
    ids=sorted({j for row in rows for b in row for j in b})
    index={j:i for i,j in enumerate(ids)}
    objective=[int(cost[j]) for j in ids]
    count=len(ids)
    ii,jj,vv,lo,hi=[],[],[],[],[]
    def constraint(cols,coeffs,lb,ub):
        i=len(lo)
        ii.extend([i]*len(cols))
        jj.extend(cols)
        vv.extend(coeffs)
        lo.append(lb)
        hi.append(ub)
    if fixed is not None:
        cols=[index[j] for j in ids if j in trips]
        constraint(cols,[1]*len(cols),fixed,fixed)
    for alternatives in rows:
        witnesses=defaultdict(list)
        slots=[]
        for bundle in alternatives:
            pos=len(objective)
            objective.append(0)
            slots.append(pos)
            for j in bundle:
                witnesses[j].append(pos)
        constraint(slots,[1]*len(slots),1,1)
        for j,cols in witnesses.items():
            constraint(cols+[index[j]],[1]*len(cols)+[-1],-np.inf,0)
    A=coo_matrix((vv,(ii,jj)),shape=(len(lo),len(objective))).tocsr()
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",message="Unrecognized options detected.*")
        sol=milp(objective,integrality=[1]*count+[0]*(len(objective)-count),
                 constraints=LinearConstraint(A,lo,hi),bounds=Bounds(0,1),
                 options={"mip_rel_gap":0.0,"time_limit":seconds,"threads":1})
    if sol.status!=0:
        raise RuntimeError(f"Open solve {sol.status} with bound {getattr(sol,'mip_dual_bound',None)}")
    assert sol.success and np.max(abs(sol.x[:count]-np.rint(sol.x[:count])))<=C.P3_TOL
    ax=A@sol.x
    assert np.max(ax-hi)<=C.P3_TOL and np.max(lo-ax)<=C.P3_TOL
    jobs=[j for j in ids if sol.x[index[j]]>.5]
    used=set(jobs)
    assert all(any(used.issuperset(b) for b in row) for row in rows)
    if fixed is not None:
        assert len(used.intersection(trips))==fixed
    value=sum(int(cost[j]) for j in jobs)
    assert abs(value-sol.fun)<1e-4 and abs(value-sol.mip_dual_bound)<1e-4 and sol.mip_gap<=1e-9
    return dict(value=value,jobs=jobs,bound=float(sol.mip_dual_bound),gap=float(sol.mip_gap),nodes=int(sol.mip_node_count))

def verified(sc,paid,f,policy,jobs):
    """Recompute the bill and check each pair from independently reconstructed visibility."""
    assert jobs==sorted(set(jobs)) and all(0<=j<len(sc["jobs"]) for j in jobs)
    K,B=state(sc,paid,f,policy)
    extra=mask(jobs)
    assert not extra & (paid|B)
    assert verify_plan(sc,f,K|extra)
    trips=[]
    bill=0
    for j in jobs:
        q=sc["jobs"][j]
        bill+=int(q["cost"])
        if q["kind"]=="trip":
            trips.append(j)
        elif policy=="c":
            assert q["parent"]>=0 and extra>>q["parent"]&1
    return len(trips),bill,trips

def solve(sc,paid,f,policy,cap=None):
    """Solve flight count first, then price over all routes at that count."""
    rows,empty=panels(sc,paid,f,policy)
    trips={t["job"] for t in sc["trips"]}
    result=dict(empty=empty,cap=cap,flights=None,cost100=None,jobs=[],trips=[],
                count_proof=None,price_proof=None)
    if empty:
        return dict(result,status="impossible")
    req=projected(rows,trips)
    low=optimize(req,trips,{j:1 for j in trips})
    count=low["value"]
    result.update(count_proof=low)
    if cap is not None and count>cap:
        return dict(result,status="beyond_two")
    price=optimize(rows,trips,[q["cost"] for q in sc["jobs"]],fixed=count)
    jobs=price["jobs"]
    n,cost,flown=verified(sc,paid,f,policy,jobs)
    assert (n,cost)==(count,price["value"])
    return dict(result,status="optimal",flights=n,cost100=cost,jobs=jobs,trips=flown,price_proof=price)

def check_repeat(sc,paid,f,r):
    """Check the capped result with the original exact 0/1/2 search."""
    check=repeat_raw(sc,paid,f)
    if r["status"]=="optimal":
        assert check["result"]=="optimal"
        p=check["plan"]
        assert (p["flights"],p["cost100"])==(r["flights"],r["cost100"])
        assert verified(sc,paid,f,"c",p["jobs"])[:2]==(r["flights"],r["cost100"])
    else:
        assert check["result"]=="refused" and check["plan"] is None
        assert check["reason"]=={"impossible":"empty panel","beyond_two":"two flights insufficient"}[r["status"]]
    return check
