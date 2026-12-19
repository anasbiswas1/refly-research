"""Exhaustive checks and deterministic development regressions."""
import sys, unittest, random
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config as C
from compile import compile_scene
from repair import RepairIndex, repair, obstruction, route_frontier, price_routes
from agent import response_scene, response_demo, port_farm, compare_farm
def tiny_index(seed):
    # Arbitrary AND/OR bundle rows test the optimiser independently of the camera sampler.
    rng=random.Random(seed)
    jobs=[dict(parent=-1) for _ in range(6)]+[dict(parent=t) for t in [0,0,1,1,2,2]]
    fee=[rng.randint(4,15) for _ in range(3)]+[rng.randint(1,6) for _ in range(9)]
    rows=[]
    for _ in range(rng.randint(2,7)):
        row=set()
        for _ in range(rng.randint(1,5)):
            procs=rng.sample(range(3,12),rng.randint(1,2))
            row.add(tuple(sorted(set(procs)|{jobs[j]['parent'] for j in procs if jobs[j]['parent']>=0})))
        rows.append(sorted(row))
    I=RepairIndex(dict(n_infeasible=0,fee=fee,rows=rows,
            sc=dict(jobs=jobs,trips=[{'job':t} for t in range(3)]),row_key=list(enumerate(range(len(rows))))))
    banned=(1<<rng.randrange(3,12)) if seed%3==0 else 0
    if seed%5==0: banned |= I.child[2]
    keep=(1<<0) if seed%2==1 else 0
    if seed%4==0: keep|=1<<3
    return I,keep & ~banned,banned

def exhaustive(I,keep,banned):
    best=None
    for subset in range(1<<len(I.fee)):
        if subset & (keep|banned) or (subset & I.trips).bit_count()>1: continue
        x=keep|subset
        if any(job['parent']>=0 and (x>>j)&1 and not (x>>job['parent'])&1
               for j,job in enumerate(I.P['sc']['jobs'])): continue
        if not all(any(all((x>>j)&1 for j in b) for b in row) for row in I.P['rows']): continue
        c=sum(price for j,price in enumerate(I.fee) if subset>>j & 1)
        if best is None or c<best: best=c
    return best

def tiny_one():
    result=Counter()
    for seed in range(C.TINY_COUNT):
        I,K,B=tiny_index(seed)
        target=exhaustive(I,K,B)
        for screen in (True,False):
            a,ok,_=repair(I,K,B,cap=None,screen=screen)
            assert ok and (None if a is None else I.cost(a))==target,(seed,a,target)
        w=obstruction(I,K,B)
        assert (w is not None)==(target is None)
        if w:
            assert not set.intersection(*(set(r[1]) for r in w))
            for i in range(len(w)):
                rest=w[:i]+w[i+1:]
                assert not rest or set.intersection(*(set(r[1]) for r in rest))
        if target is not None:
            a,ok,_=repair(I,K,B,cap=None,ceiling=target)
            assert a is None and ok
        result['feasible' if target is not None else 'infeasible']+=1
    # An impossible required site must fail before optimisation.
    sc=response_scene('A').P['sc']
    sc['vis'][:,0]=False
    bad=compile_scene(sc,[1])
    assert bad['n_infeasible']>0
    try: RepairIndex(bad)
    except ValueError: pass
    else: raise AssertionError('Impossible site accepted')
    return dict(result)

def tiny_two():
    counts=Counter()
    for seed in range(C.TINY_COUNT):
        I,K,B=tiny_index(seed)
        parts,R=route_frontier(I,K,B)
        choices=[]
        for subset in range(1<<len(I.fee)):
            if subset & (K|B) or (subset & I.trips).bit_count()>2: continue
            x=subset|K
            if any(jb['parent']>=0 and (x>>j)&1 and not (x>>jb['parent'])&1
                   for j,jb in enumerate(I.P['sc']['jobs'])): continue
            if all(any(all(x>>j&1 for j in b) for b in row) for row in I.P['rows']):
                choices.append((I.cost(subset),subset & I.trips))
        assert set(R)=={m for c,m in choices}
        best,closed,_=price_routes(I,parts,R,None)
        assert closed and (None if best is None else I.cost(best))==min((c for c,m in choices),default=None)
        counts['feasible' if choices else 'infeasible']+=1
    return dict(counts)


class Port(unittest.TestCase):
    def test_01_small(self):
        for label, check, (yes, no) in zip(("one", "two"), (tiny_one, tiny_two), C.TINY_EXPECTED):
            counts = check()
            self.assertEqual(counts, {"feasible":yes,"infeasible":no})
            print(label, counts, flush=True)
        self.assertEqual(len(response_demo()), 4)

    def test_02_farm_zero(self):
        observed, cached = port_farm(0)
        compare_farm(0, observed)
        print("Farm 0 passes", "from checkpoint" if cached else "from recomputation", flush=True)

    def test_03_all_farms(self):
        for i in range(C.DEV_FARMS):
            with self.subTest(farm=i):
                observed, cached = port_farm(i)
                compare_farm(i, observed)
                print("Farm",i,"matches", "from checkpoint" if cached else "from recomputation", flush=True)

if __name__ == "__main__":
    unittest.main()
