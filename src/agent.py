"""State transitions for a known loss and the original two-panel examples."""
import numpy as np
import pandas as pd
import config as C
from scene import LOSSES
from compile import compile_scene, loss_kind
from verify import strict_ok
from repair import (bits, mask, RepairIndex, repair, obstruction,
                    route_frontier, price_routes, row_scan)
from exchange import trip_greedy, paired_panel
def response_scene(loss,split=False):
    # Transparent two-panel fixture with prescribed visibility.
    # Raw A (P0) can be replayed. B (P1) has no replay. New imagery comes from C.
    sites=np.array([[0.,0.,0.],[0.,1.,0.]])
    pts=[[-3.,0.,5.],[3.,0.,5.]]
    vis=[[True,True],[True,True]]
    raws=[dict(cam=0),dict(cam=1)]
    prods=[[(0,()),(2,(0,))],[(1,())]]
    jobs=[dict(kind='proc',parent=-1,cost=2,svc=2,raw=0)]
    trips=[]
    for k in range(2 if split else 1):
        t=len(jobs); trips.append({'job':t,'cam':2})
        jobs.extend([dict(kind='trip',parent=-1,cost=9),dict(kind='proc',parent=t,cost=1,svc=2,raw=2+k)])
        pts.append([-2.,float(k),5.])
        vis.append([k==0,k==1] if split else [True,True])
        raws.append(dict(cam=2)); prods.append([(2,(t,t+1))])
    sc=dict(n=2,centre=sites,pos=np.array(pts),vis=np.array(vis),raws=raws,products=prods,jobs=jobs,trips=trips)
    return RepairIndex(compile_scene(sc,[LOSSES.index(loss)]))

def response_demo():
    results=[]
    for loss,fail,split in [('P0',False,False),('A',False,False),('P0',True,False),('P0',True,True)]:
        I=response_scene(loss,split)
        have=banned=spent=trips=0
        events=[]
        while not strict_ok(I,have):
            add,closed,_=repair(I,have,banned,cap=None)
            assert closed
            if add is None:
                conflict=obstruction(I,have,banned)
                assert conflict
                events.append(('no common trip',conflict))
                break
            assert strict_ok(I,have|add)
            ready=[i for i in bits(add) if I.P['sc']['jobs'][i]['parent']<0 or
                   have & (1<<I.P['sc']['jobs'][i]['parent'])]
            j=min(ready,key=lambda j:(I.fee[j],j))
            spent+=I.fee[j]
            if (1<<j)&I.trips:
                trips+=1
                banned|=I.trips & ~(1<<j)
            if fail and j==0:
                banned|=1<<j
                events.append('replay failed')
            else:
                have|=1<<j
                events.append(['replay A','fly C','process C'][j])
        results.append(dict(withdrawn=loss,split=split,spent=spent,trips=trips,
                            verified=strict_ok(I,have),trace=str(events)))
    assert [r['spent'] for r in results]==[2,10,12,2]
    assert [r['verified'] for r in results]==[True,True,True,False]
    return pd.DataFrame(results)

def lost_jobs(sc,f):
    # Invalidate every affected product. The paid cost remains in the mission ledger.
    fc,fs=loss_kind(f)
    drop=0
    for j,job in enumerate(sc['jobs']):
        if job['kind']=='trip':
            affected=sc['trips'][job['trip']]['cam']==fc
        else:
            affected=(job['svc']==fs or sc['raws'][job['raw']]['cam']==fc)
        if affected: drop |= 1<<j
    return drop

def after_loss(i):
    # Use block + band, dispatch 20 and a nominally complete starting plan.
    P,_=paired_panel(i,True,C.DEV_DISPATCH)
    sc=P['sc']
    nominal=compile_scene(sc,[0])
    if nominal['n_infeasible']:
        return [dict(farm=i,source=LOSSES[f],status='no initial coverage') for f in C.DEV_LOSSES]
    init=mask(np.flatnonzero(trip_greedy(nominal)))
    output=[]
    for f in C.DEV_LOSSES:
        R=compile_scene(sc,[f])
        row=dict(farm=i,source=LOSSES[f],sunk=int(sum(P['fee'][j] for j in bits(init))),initial_jobs=list(bits(init)))
        if R['n_infeasible']:
            row.update(status='catalogue infeasible',missing=sorted(R['impossible']))
        else:
            I=RepairIndex(R)
            blocked=lost_jobs(sc,f)
            keep=init & ~blocked
            if strict_ok(I,keep):
                row.update(status='already valid',extra_cost=0,added=[],exact=True)
            else:
                opt,zero,_=I.project(keep,blocked)
                # Minimise the number of new trips first for a known withdrawal.
                forbid=blocked | (I.trips & ~keep) if zero else blocked
                add,closed,stat=repair(I,keep,forbid,cap=C.PRICE_CAP)
                if add is None:
                    reason=obstruction(I,keep,blocked)
                    assert reason and closed
                    row.update(status='one flight insufficient',obstruction=reason)
                else:
                    assert not add & blocked and strict_ok(I,keep|add)
                    assert (add & I.trips).bit_count()<=1
                    row.update(status='one flight' if add & I.trips else 'processing only',
                        exact=closed,extra_cost=I.cost(add),added=list(bits(add)),zero_feasible=zero)
        output.append(row)
    return output

def two_trip_extension(i,records):
    # Price two trips only if none of 0 or 1 can restore coverage.
    # This is a minimum-trip-first policy, conditional on the supplied catalogue.
    sc=paired_panel(i,True,C.DEV_DISPATCH)[0]['sc']
    out=[]
    for row in records:
        if row['status']!='one flight insufficient': continue
        f=LOSSES.index(row['source'])
        I=RepairIndex(compile_scene(sc,[f]))
        banned=lost_jobs(sc,f)
        keep=mask(row['initial_jobs']) & ~banned
        parts,routes=route_frontier(I,keep,banned)
        assert all(t.bit_count()==2 for t in routes)
        y,closed,count=price_routes(I,parts,routes,C.PRICE_CAP)
        res=dict(farm=i,source=row['source'],eligible=len(routes),priced=count,exact=closed)
        if y is not None:
            assert not (y & banned) and strict_ok(I,keep|y)
            res.update(status='two flights',added=list(bits(y)),extra_cost=I.cost(y))
        else:
            res.update(status='more than two required')
        out.append(res)
    return out

def scan_check(i,records):
    sc=paired_panel(i,True,C.DEV_DISPATCH)[0]['sc']
    output=[]
    for entry in records:
        if entry['status']!='one flight insufficient': continue
        f=LOSSES.index(entry['source'])
        I=RepairIndex(compile_scene(sc,[f]))
        B=lost_jobs(sc,f)
        K=mask(entry['initial_jobs']) & ~B
        n=(I.trips & ~(K|B)).bit_count()
        _,a=route_frontier(I,K,B)
        b=row_scan(I,K,B)
        assert set(a)==set(b)
        output.append(dict(farm=i,source=entry['source'],pairs=n*(n-1)//2,passing=len(a)))
    return output

def exact_followup(i,records,entries):
    # Optional exact audit of only the cases that could not certify cost under the node cap.
    # Limit each fixed trip set to 4096 nodes. Preserve the original result for comparison.
    sc=paired_panel(i,True,C.DEV_DISPATCH)[0]['sc']
    out=[]
    for y in entries:
        if y.get('exact') is not False: continue
        rec=next(x for x in records if x['source']==y['source'])
        f=LOSSES.index(y['source'])
        I=RepairIndex(compile_scene(sc,[f])); B=lost_jobs(sc,f)
        K=mask(rec['initial_jobs']) & ~B
        p,opts=route_frontier(I,K,B)
        count=min(x.bit_count() for x in opts)
        pick,proof,prices=price_routes(I,p,[x for x in opts if x.bit_count()==count],C.PRICE_FOLLOWUP)
        assert strict_ok(I,K|pick)
        out.append(dict(farm=i,source=y['source'],initial=y['extra_cost'],revised=I.cost(pick),
                        extra_jobs=list(bits(pick)),proved=proof,priced=prices))
    return out

# The same checkpoint envelope is used by the paired development comparison.
def digest(obj):
    import hashlib, json
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def fingerprint(extra=()):
    import hashlib, platform, scipy
    code = {name: hashlib.sha256((C.SRC / (name + ".py")).read_bytes()).hexdigest()
            for name in C.CORE + tuple(extra)}
    return digest([code, hashlib.sha256(C.V2_RECORDS.read_bytes()).hexdigest(),
                   platform.python_version(), np.__version__, scipy.__version__, pd.__version__, platform.machine()])

def save_text(path, text):
    import os, uuid
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".part")
    try:
        temp.write_text(text, encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)

def checkpoint(store, key, name, compute, check):
    import json
    p = store / key / (name + ".json")
    if p.exists():
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
            if (obj["key"] == key and obj["name"] == name and digest(obj["payload"]) == obj["digest"]):
                check(obj["payload"])
                return obj["payload"], True
        except (KeyError, TypeError, ValueError, AssertionError, IndexError):
            pass
        print("Rebuilding invalid checkpoint", name)
    data = json.loads(json.dumps(compute(), allow_nan=False))
    check(data)
    save_text(p, json.dumps(dict(key=key, name=name, payload=data, digest=digest(data)), allow_nan=False))
    return data, False

def repeat_farm(i):
    from milp import crosscheck
    from exchange import paired_study
    paired = paired_study(i)
    records = after_loss(i)
    ext = two_trip_extension(i, records)
    return dict(paired=paired, responses=records, extension=ext, route_check=scan_check(i, records),
                followup=exact_followup(i, records, records + ext), milp=crosscheck(i, records, ext))

def compare_farm(i, actual):
    import json
    stored = json.loads(C.V2_RECORDS.read_text())
    assert set(actual) == {"paired", "responses", "extension", "route_check", "followup", "milp"}
    for name in actual:
        expected = [r for r in stored[name] if r["farm"] == i]
        if name == "milp":
            # The chosen integer jobs need not be unique at a fixed optimum.
            columns = ("farm","source","result","trips","cost","mip_status","mip_trips","mip_cost")
            view = lambda rows: [tuple(r.get(k) for k in columns) for r in rows]
            assert view(actual[name]) == view(expected), (i,name,view(actual[name]),view(expected))
        else:
            assert actual[name] == expected, (i, name, "deterministic record mismatch")
    assert len(actual["responses"]) == len(actual["milp"]) == len(C.DEV_LOSSES)

def port_farm(i):
    assert i in range(C.DEV_FARMS)
    return checkpoint(C.PORT_CACHE, fingerprint(), f"farm_{i:02d}", lambda: repeat_farm(i),
                      lambda result: compare_farm(i, result))
