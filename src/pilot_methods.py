"""Time the same recovery choices from a fixed paid mission."""
from collections import defaultdict
from itertools import combinations
from time import perf_counter
import warnings
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix
from compile import loss_kind, undominated, compile_scene
from repair import (mask,bits,RepairIndex,price_routes,route_frontier,
                    row_scan,obstruction,minimal_options,processing_search)
from agent import lost_jobs
from baselines import blocked_for
from pilot_scene import valid_angle,verify_plan
import config as C

def pairs(sc,site,usable,independent=False):
    vis=sc["check_vis" if independent else "vis"]
    ids=np.flatnonzero(usable & vis[:,site])
    i,j=np.triu_indices(len(ids),1)
    a,b=ids[i],ids[j]
    rays=sc["pos"][ids]-sc["centre"][site]
    if independent:
        ok=valid_angle(rays[i],rays[j])
    else:
        rays=rays/np.linalg.norm(rays,axis=1,keepdims=True)
        cosine=np.clip((rays@rays.T)[i,j],-1,1)
        lo,hi=C.PAIR_ANGLE_DEG
        angle=np.degrees(np.arccos(cosine))
        ok=(angle>=lo-1e-9)&(angle<=hi+1e-9)
    return [(int(x),int(y)) for x,y in zip(a[ok],b[ok]) if sc["raws"][x]["cam"]!=sc["raws"][y]["cam"]]

def compile_remaining(sc,f,K,B):
    # Only remove a panel after finding a surviving, fully paid pair.
    fc,fs=loss_kind(f)
    options=[]
    for r,prods in zip(sc["raws"],sc["products"]):
        allowed=[b for s,b in prods if s!=fs and r["cam"]!=fc and not mask(b)&B]
        if any(not mask(b)&~K for b in allowed): allowed=[()]
        options.append(allowed)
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

def raw_tier(sc,f,K,B):
    # Independent witness test. Each raw can use a surviving service or one new parent.
    fc,fs=loss_kind(f)
    parent=[]
    for r,products in zip(sc['raws'],sc['products']):
        opts=[jobs for s,jobs in products if s!=fs and r['cam']!=fc and all(not (B>>j&1) for j in jobs)]
        if not opts:
            parent.append(None)
        elif r['kind']=='hist':
            parent.append(0)
        else:
            parent.append((1<<sc['trips'][r['trip']]['job']) & ~K)
    usable=np.array([t is not None for t in parent])
    cover=defaultdict(int)
    for i in range(sc['n']):
        for x,y in pairs(sc,i,usable,True):
            cover[parent[x]|parent[y]] |= 1<<i
    goal=(1<<sc['n'])-1
    if cover[0]==goal: return 0
    ts=[1<<t['job'] for t in sc['trips'] if not ((K|B)>>t['job']&1)]
    if any(cover[0]|cover[t]==goal for t in ts): return 1
    if any(cover[0]|cover[x]|cover[y]|cover.get(x|y,0)==goal for x,y in combinations(ts,2)): return 2
    return None

def search(sc,paid,f,method,notify):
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
    if method=="binary":
        rec=binary(sc,f,K,B)
        notify("solver",rec)
        if rec["mip_status"]=="infeasible":
            refuse("binary infeasible")
        else:
            if "mip_jobs" in rec: publish(mask(rec["mip_jobs"]))
            if rec["mip_status"]=="optimal":
                assert best and best[:2]==(rec['mip_trips'],rec['mip_cost'])
                notify("minimum",best[0])
                notify("proof",dict(result="optimal",cost100=best[1]))
        return
    P=compile_remaining(sc,f,K,B)
    if P["n_infeasible"]:
        refuse("empty panel",panels=P["impossible"])
        return
    I=RepairIndex(P)
    if method in ("d","multi"):
        for start in range(1 if method=="d" else C.P3_FIRST):
            extra=greedy_start(I,K,B,C.MAX_NEW_FLIGHTS,start)
            if extra is not None: publish(extra)
        return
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
    # Both exact enumeration methods call this same processing search.
    for cap in (C.PRICE_CAP,C.PRICE_FOLLOWUP,None):
        closed=True
        for t in choices:
            if best and I.cost(t)>=best[1]:break
            rows=set()
            for group in parts:
                row=minimal_options(b for required,opts in group.items() if not required&~t for b in opts)
                assert row
                if row!=(0,):rows.add(row)
            val,done,nodes=processing_search(tuple(sorted(rows)),I.fee,cap,
                            None if not best else best[1]-I.cost(t))
            if not done:closed=False
            if not best or I.cost(t|val)<best[1]:publish(t|val)
        notify("bound",dict(cap=cap,closed=closed,upper100=best[1],lower100=best[1] if closed else min(I.cost(t) for t in choices)))
        if closed:
            assert best[0]==tier
            notify("proof",dict(result="optimal",cost100=best[1]))
            return


from exchange import prune
pairs_for_binary=pairs
def nominal_greedy(P):
    """Group new processing jobs by trip, then prune at the true job prices."""
    if P['n_infeasible']:
        raise ValueError('Full coverage is impossible. Record infeasibility for this map.')
    sc, jobs, fee = P['sc'], P['sc']['jobs'], P['fee']
    children = defaultdict(list)
    estimate = fee.copy()
    for j,job in enumerate(jobs):
        if job['parent'] >= 0:
            children[job['parent']].append(j)
    for parent, child in children.items():
        costs = defaultdict(list)
        for j in child:
            costs[jobs[j]['raw']].append(int(fee[j]))
        assert all(len(v)==3 for v in costs.values())
        estimate[parent] += sum(sum(sorted(v)[:2]) for v in costs.values())
    # Each projected bundle has one or two elements. A bit represents a panel-loss row.
    bundles = defaultdict(int)
    for i, row in enumerate(P['rows']):
        for bundle in row:
            b = tuple(j for j in bundle if jobs[j]['parent'] < 0)
            assert 1 <= len(b) <= 2
            bundles[b] |= 1 << i
    picked = set()
    while True:
        residual = defaultdict(int)
        for b, bits in bundles.items():
            residual[tuple(j for j in b if j not in picked)] |= bits
        done = residual.pop((),0)
        if done.bit_count()==len(P['rows']):
            break
        options = {b:v & ~done for b,v in residual.items() if v & ~done}
        def rank(b):
            hit = options[b]
            if len(b)==2:
                hit |= options.get((b[0],),0) | options.get((b[1],),0)
            cost = sum(int(estimate[j]) for j in b)
            return (cost / hit.bit_count(),cost,b)
        picked.update(min(options,key=rank))
    x = np.zeros(len(fee),dtype=bool)
    for j in picked:
        x[j] = True
        x[children[j]] = True
    x = prune(P,x)
    assert all(job['parent']<0 or x[job['parent']] for j,job in enumerate(jobs) if x[j])
    if not verify_plan(sc,0,mask(np.flatnonzero(x))):
        raise ValueError('Plan fails at least one panel under at least one possible loss.')
    return x


def greedy_start(I, keep, banned, max_new_flights, start):
    """Return the extra-job mask, or None when greedy finds no permitted proposal.

    Use None for max_new_flights only for an uncapped diagnostic. Never dispatch
    that diagnostic plan. The caller handles an impossible compiled scene.
    """
    if keep & banned:
        raise ValueError("Paid and blocked jobs must be disjoint.")
    jobs = I.P["sc"]["jobs"]
    estimate = I.fee.copy()
    for t in bits(I.trips & ~(keep | banned)):
        # Same estimate as v2, restricted to available processing services.
        by_raw = {}
        for j in bits(I.child[t] & ~banned & ~I.trips):
            by_raw.setdefault(jobs[j]["raw"], []).append(I.fee[j])
        estimate[t] += sum(sum(sorted(v)[:2]) for v in by_raw.values())

    # A new trip brings its eligible processing jobs. A paid trip is already
    # available, so any unpaid processing on its frames is priced separately.
    grouped = {}
    missing = I.deficits(keep)
    for k, i in enumerate(missing):
        for bundle in I.P["rows"][i]:
            if any((banned >> j) & 1 for j in bundle):
                continue
            key = tuple(j for j in bundle if not ((keep >> j) & 1)
                        and (jobs[j]["parent"] < 0 or (keep >> jobs[j]["parent"]) & 1))
            assert 1 <= len(key) <= 2
            grouped[key] = grouped.get(key, 0) | (1 << k)

    picked = set()
    while True:
        residual = {}
        for key, rows in grouped.items():
            left = tuple(j for j in key if j not in picked)
            residual[left] = residual.get(left, 0) | rows
        done = residual.pop((), 0)
        if done.bit_count() == len(missing):
            break
        used = sum((I.trips >> j) & 1 for j in picked)
        options = {}
        for key, rows in residual.items():
            flights = used + sum((I.trips >> j) & 1 for j in key)
            if max_new_flights is not None and flights > max_new_flights:
                continue
            if rows & ~done:
                options[key] = rows & ~done
        if not options:
            return None

        def rank(key):
            hit = options[key]
            if len(key) == 2:
                hit |= options.get((key[0],), 0) | options.get((key[1],), 0)
            cost = sum(estimate[j] for j in key)
            return cost / hit.bit_count(), cost, key

        ordered=sorted(options,key=rank)
        k=0 if picked else start
        if k>=len(ordered):return None
        picked.update(ordered[k])

    # Prune at true prices. A paid job is never removed or charged again.
    extra = 0
    for j in picked:
        extra |= I.child.get(j, 1 << j) & ~banned
    assert not extra & (keep | banned)
    for j in sorted(bits(extra), key=lambda x: (-I.fee[x], x)):
        if (extra >> j) & 1:
            trial = extra & ~I.child.get(j, 1 << j)
            if not I.deficits(keep | trial):
                extra = trial
    assert max_new_flights is None or (extra & I.trips).bit_count() <= max_new_flights
    # The caller verifies each improving candidate from raw records.
    return extra

def binary(sc,f,keep,banned,seconds=C.P3_LIMIT,flight_limit=C.MAX_NEW_FLIGHTS):
    J=sc['jobs']; n=len(J)
    cost=[int(j['cost']) for j in J]
    weight=1+sum(cost)
    obj=[0 if keep>>j&1 else cost[j]+weight*(jb['kind']=='trip') for j,jb in enumerate(J)]
    lower=[int(keep>>j&1) for j in range(n)]
    upper=[1-int(banned>>j&1) for j in range(n)]
    trip=[j for j,q in enumerate(J) if q['kind']=='trip' and not keep>>j&1]
    I=[]; H=[]; V=[]; rhs=[]
    def row(terms,v):
        for j,a in terms: I.append(len(rhs));H.append(j);V.append(a)
        rhs.append(v)
    def add():
        lower.append(0); upper.append(1); obj.append(0)
        return len(obj)-1
    row([(j,1) for j in trip],flight_limit)
    for j,q in enumerate(J):
        if q['parent']>=0: row([(j,1),(q['parent'],-1)],0)
    # Each available raw needs one surviving derivative. Count no additional processing
    # if a valid original product already exists. All geometric pairs are built afresh.
    fc,fs=loss_kind(f); raw={}; active=set()
    for j,prods in enumerate(sc['products']):
        if sc['raws'][j]['cam']==fc: continue
        good=[jobs for svc,jobs in prods if svc!=fs and all(not banned>>i&1 for i in jobs)]
        if not good: continue
        raw[j]=add()
        if any(all(keep>>u&1 for u in b) for b in good): active.add(j)
        if () not in good: row([(raw[j],1)]+[(b[-1],-1) for b in good],0)
    pairs={}
    usable=np.array([j in raw for j in range(len(sc["raws"]))])
    for s in range(sc['n']):
        use=[]
        links=pairs_for_binary(sc,s,usable,True)
        if any(a in active and b in active for a,b in links):continue
        for a,b in links:
            if (a,b) not in pairs:
                y=add(); pairs[a,b]=y
                row([(y,1),(raw[a],-1)],0);row([(y,1),(raw[b],-1)],0)
            use.append(pairs[a,b])
        if not use: return {'mip_status':'infeasible','mip_reason':'empty geometric row'}
        row([(j,-1) for j in use],-1)
    A=coo_matrix((V,(I,H)),shape=(len(rhs),len(obj))).tocsr()
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",message="Unrecognized options detected.*")
        ans=milp(obj,integrality=[1]*n+[0]*(len(obj)-n),
             constraints=LinearConstraint(A,-np.inf,rhs),bounds=Bounds(lower,upper),
             options={'time_limit':seconds,'mip_rel_gap':0.0,'threads':1})
    rec={'mip_status':{0:'optimal',2:'infeasible',1:'limit'}.get(ans.status,'unresolved')}
    for field in ("mip_gap","mip_dual_bound"):
        val=getattr(ans,field,None)
        if val is not None and np.isfinite(val):rec[field]=float(val)
    if ans.x is not None:
        approved=mask(np.flatnonzero(ans.x[:n]>.5))
        dx=approved & ~keep
        assert approved & keep ==keep and not approved & banned
        assert np.max(abs(ans.x[:n]-np.rint(ans.x[:n])))<=C.P3_TOL
        assert np.max(A@ans.x-np.asarray(rhs))<=C.P3_TOL
        flights=sum((dx>>t)&1 for t in trip)
        paid=sum(cost[j] for j in bits(dx))
        assert flights<=flight_limit and abs(ans.fun-(weight*flights+paid))<1e-4
        rec.update(mip_trips=flights,mip_cost=paid,mip_jobs=list(bits(dx)))
    return rec
