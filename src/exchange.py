"""Trip-aware initial plans and the original static exchange experiments."""
from collections import Counter, defaultdict
from itertools import combinations
import time, io, hashlib, itertools
import numpy as np
import pandas as pd
import config as C
from scene import seed_of, make_scene
from compile import compile_scene
from verify import check_all, strict_ok
from repair import bits, mask, RepairIndex, repair

CASES = pd.read_csv(io.StringIO(C.LEGACY_TABLE))
def farm(r):
    return compile_scene(make_scene(r.panels,r.concentration,r.retention,r.seed,variation=True))

def prune(P, x):
    ent, erow, fee, jobs = P['ent'], P['erow'], P['fee'], P['sc']['jobs']
    n_rows = len(P['rows'])
    sat_e = ((ent < 0) | x[np.maximum(ent, 0)]).all(axis=1)
    sat_n = np.bincount(erow[sat_e], minlength=n_rows)
    flat = ent.ravel()
    owner = np.repeat(np.arange(len(ent)), 4)
    ok = flat >= 0
    order = np.argsort(flat[ok], kind='stable')
    j_sorted, e_sorted = flat[ok][order], owner[ok][order]
    j_start = np.searchsorted(j_sorted, np.arange(len(fee)))
    j_end = np.searchsorted(j_sorted, np.arange(len(fee)), side='right')
    children = {}
    for j, jb in enumerate(jobs):
        if jb['parent'] >= 0:
            children.setdefault(jb['parent'], []).append(j)
    for j in sorted(np.flatnonzero(x), key=lambda i: (-fee[i], i)):
        if not x[j]:
            continue
        drop = [j] + [c for c in children.get(j, []) if x[c]]
        hit = np.unique(np.concatenate([e_sorted[j_start[d]:j_end[d]] for d in drop]))
        hit = hit[sat_e[hit]]
        lost = np.bincount(erow[hit], minlength=n_rows)
        if np.all(sat_n - lost > 0):
            x[drop] = False
            sat_e[hit] = False
            sat_n -= lost
    return x

def trip_greedy(P):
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
    if not check_all(P,x):
        raise ValueError('Plan fails at least one panel under at least one possible loss.')
    return x

def exchanges(I,start,rounds=C.EXCHANGE_ROUNDS,cap=C.PRICE_CAP,screen=True,depth=C.EXCHANGE_DEPTH):
    # This outer loop modifies unexecuted proposals only. It gives no global optimum.
    assert strict_ok(I,start)
    base=start; history=[]; total=Counter()
    for step in range(rounds):
        trips=list(bits(base & I.trips))
        # A row fails after a removal if every current support used a removed trip.
        supports=[[g for g,procs in row.items()
                   if not g & ~base and any(not p & ~base for p in procs)] for row in I.rows]
        assert all(supports)
        best=base; best_move=None
        groups=[D for k in range(1,depth+1) for D in combinations(trips,k)]
        groups.sort(key=lambda D:(-I.cost(I.deletion(D)&base),D))
        for D in groups:
            banned=I.deletion(D); keep=base & ~banned
            left=I.cost(best)-I.cost(keep)
            if left<=0: continue
            holes=[i for i,supp in enumerate(supports) if all(g & banned for g in supp)]
            add,cert,counts=repair(I,keep,banned,cap,left,holes,screen)
            total.update(counts)
            if add is not None:
                assert I.cost(keep|add)<I.cost(best)
                best=keep|add; best_move=(D,add)
        if best==base: break
        assert strict_ok(I,best)
        history.append(dict(removed_trips=list(best_move[0]),added_jobs=list(bits(best_move[1])),
                            cost=I.cost(best)))
        base=best
    return base,history,total

def dev_map(r,rounds=C.EXCHANGE_ROUNDS,cap=C.PRICE_CAP):
    t0=time.perf_counter()
    P=farm(r)
    if P['n_infeasible']:
        return dict(key=r.key,status='structurally infeasible',missing=P['n_infeasible'])
    I=RepairIndex(P)
    greedy=mask(np.flatnonzero(trip_greedy(P)))
    assert I.cost(greedy)==r.trip_cost
    init_s=time.perf_counter()-t0
    x,log,stat=exchanges(I,greedy,rounds,cap)
    end_s=time.perf_counter()-t0
    assert r.best_bound<=I.cost(x)<=I.cost(greedy)
    return dict(key=r.key,panels=r.panels,status='verified',initial=r.trip_cost,after=I.cost(x),
        saved_pct=100*(1-I.cost(x)/I.cost(greedy)),archive=r.best_cost,bound=r.best_bound,
        before_trips=r.trip_count,after_trips=(x & I.trips).bit_count(),init_s=round(init_s,3),
        total_s=round(end_s,3),moves=len(log),trace=log,selected=list(bits(x)),**stat)

def paired_panel(i,band,dispatch):
    # One common seed per farm, fixed fee permutation outside route generation.
    seed=seed_of(C.NS_DEV,i)
    conc=C.CFG['concentration'][(i//2)%2]
    ret=C.CFG['retention'][i%2]
    sc=make_scene(C.DEV_SIZE,conc,ret,seed,variation=band)
    perm=np.random.default_rng(seed_of(C.NS_DEV_FEES,i)).permutation(C.DEV_PRICES)
    sc['fee_of']={s:int(x)/C.COST_SCALE for s,x in enumerate(perm)}
    for j in sc['jobs']:
        if j['kind']=='trip':
            j['cost']+=C.COST_SCALE*(dispatch-int(C.DISPATCH_FEES[int(band)]))
        else: j['cost']=int(perm[j['svc']])
    # Verify that all actual experimental common inputs stayed paired.
    m=sc['n_hist']+C.DEV_SURVEY_BLOCKS*C.CFG['trips']['shots']
    assert sum(t['kind']=='block' for t in sc['trips'])==C.DEV_SURVEY_BLOCKS
    assert all(len(t['shots'])==8 for t in sc['trips'] if t['kind']=='band4')
    h=hashlib.sha256()
    for arr in [sc['pos'][:m],sc['vis'][:m],sc['centre'],perm]:
        h.update(np.asarray(arr).tobytes())
    h.update(repr([(r['cam'],r['svc0'],r['retained']) for r in sc['raws'][:m]]).encode())
    return compile_scene(sc),h.hexdigest()

def paired_study(i):
    out=[]; tags=set()
    for band,dispatch in itertools.product(C.DEV_BANDS,map(int,C.DISPATCH_FEES)):
        P,tag=paired_panel(i,band,dispatch); tags.add(tag)
        r=dict(farm=i,band=band,dispatch=dispatch,common_inputs=tag,omitted=P['n_infeasible'])
        if r['omitted']:
            r['status']='structurally infeasible'
        else:
            I=RepairIndex(P)
            g=mask(np.flatnonzero(trip_greedy(P)))
            x,moves,stats=exchanges(I,g,rounds=C.EXCHANGE_ROUNDS,cap=C.PRICE_CAP)
            # Same search, but with greedy processing alone.
            y,_,_=exchanges(I,g,rounds=C.EXCHANGE_ROUNDS,cap=0)
            r.update(status='verified',initial=I.cost(g),after=I.cost(x),
                     simple=I.cost(y),saved_pct=100*(1-I.cost(x)/I.cost(g)),
                     vs_simple_pct=100*(1-I.cost(x)/I.cost(y)),selected=list(bits(x)),
                     greedy_jobs=list(bits(g)),simple_jobs=list(bits(y)),trace=moves)
        out.append(r)
    assert len(tags)==1
    return out
