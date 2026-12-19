"""No pilot instance is generated during fixture tests."""
import unittest,sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
import config as C
from scene import seed_of,LOSSES
from pilot_scene import validated,valid_angle,verify_plan
from pilot_methods import compile_scene,nominal_greedy
from retry_methods import search
from retry_engine import timed,read,design
from repair import mask
from baselines import greedy_repair
from agent import digest

class Timing(unittest.TestCase):
    def test_manifest(self):
        farms=list(design())
        self.assertEqual(len(farms),32)
        self.assertEqual(len({s for e in farms for s in e["spec"]["seeds"].values()}),32*len(C.P3_STREAMS))
        rows=[r for e in farms for r in e["runs"]]
        self.assertEqual(len(set(r["uid"] for r in rows)),992)
        self.assertEqual(sum(r["repeat"] for r in rows),96)
        for entry in farms:
            order=[r["method"] for r in entry["runs"] if r["source"]==C.SERVICES[0] and not r["repeat"] and r["method"] in C.P3_REPEATS]
            self.assertEqual(order[::-1],[r["method"] for r in entry["runs"] if r["repeat"]])
    def test_boundaries(self):
        for x in C.PAIR_ANGLE_DEG:
            for eps in (-.001,0,.001):
                a=np.deg2rad(x+eps)
                self.assertEqual(bool(valid_angle(np.array([1.,0.,0.]),np.array([np.cos(a),np.sin(a),0.]))),C.PAIR_ANGLE_DEG[0]<=x+eps<=C.PAIR_ANGLE_DEG[1])
    def test_layouts(self):
        for size in C.P3_LAYOUTS:
            spec=dict(size=size,assignment="balanced",retention=.25,seeds={k:seed_of(C.P3_WARM,size,k) for k in C.P3_STREAMS})
            sc=validated(spec)
            self.assertEqual(sc["n"],size)
            P=compile_scene(sc,[0])
            K=mask(np.flatnonzero(nominal_greedy(P)))
            self.assertTrue(verify_plan(sc,0,K))
            parent=next(q["parent"] for j,q in enumerate(sc["jobs"]) if q["parent"]>=0 and K>>j&1)
            self.assertFalse(verify_plan(sc,0,K & ~(1<<parent)))
            sc["vis"][:,0]=False;sc["check_vis"][:,0]=False
            self.assertFalse(verify_plan(sc,0,K))
            events=[]
            search(sc,K,LOSSES.index(C.SERVICES[0]),"a",lambda k,v:events.append(v))
            self.assertEqual(events[-1]["result"],"refused")
            self.assertTrue(timed(sc,K,1,"scan",limit=0)["timeout"])
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.json"
            p.write_text(json.dumps(dict(row=[1],sha256=digest([0]))))
            with self.assertRaises(AssertionError):read(p)

class Prices(unittest.TestCase):
    def test_products(self):
        from retry_methods import cheapest
        # One frame, two service options, the same trip. The last product is paid.
        sc = dict(jobs=[{}, dict(kind="proc", raw=0, parent=0, cost=1),
                           dict(kind="proc", raw=0, parent=0, cost=4)])
        opts = [(0,1),(0,2)]
        self.assertEqual(cheapest(sc, 0, opts, 0), [(0,1)])
        self.assertEqual(cheapest(sc, 0, opts[1:], 1), [(0,2)])
        self.assertEqual(cheapest(sc, 0, opts, 5), [()])
        self.assertEqual(cheapest(sc, 0, [], 0), [])
        self.assertEqual(cheapest(sc, 0, [()], 0), [()])
        sc["jobs"][2].update(parent=-1)
        with self.assertRaises(AssertionError):
            cheapest(sc, 0, [(0,1),(2,)], 0)

    def test_small_prices(self):
        import random
        from retry_methods import split_rows, price
        from repair import bits
        rng = random.Random(C.P3B_PRICE_SEED)
        def trial(rows, fees):
            def covers(x):
                return all(any(b & ~x == 0 for b in r) for r in rows)
            def charge(x):
                return sum(fees[i] for i in bits(x))
            optimum = min(charge(x) for x in range(1 << len(fees)) if covers(x))
            instance, memo = split_rows(rows), {}
            for cap in (0, 1, None):
                chosen, done, count = price(instance, fees, cap, memo)
                self.assertTrue(covers(chosen), (rows, chosen))
                if cap is not None:
                    self.assertLessEqual(count, cap)
                else:
                    self.assertTrue(done)
                if done:
                    self.assertEqual(charge(chosen), optimum)
            self.assertEqual(price(instance, fees, 0, memo), (chosen, True, 0))
        trial([], [])
        trial([(1,1,3),(1,1,3),(3,5),(8,16),(0,)], [3,1,2,1,2])
        trial([(3,5),(1,2,4),(2,4),(8,16),(8,16,32)], [4,3,2,2,3,1])
        for _ in range(C.P3B_PRICE_TRIALS):
            n = rng.randrange(3,10)
            fees = [rng.randrange(1,8) for _ in range(n)]
            rows = [tuple(mask(rng.sample(range(n), rng.choice((1,2))))
                          for _ in range(rng.randrange(1,7))) for _ in range(rng.randrange(1,10))]
            trial(rows, fees)

    def test_stream_separation(self):
        from pilot_scene import design as prior
        def seeds(sequence):
            return {k for e in sequence for k in e["spec"]["seeds"].values()}
        self.assertFalse(seeds(prior()) & seeds(design()))
        self.assertNotIn(C.NS_TIMING_RETRY, {C.NS_TIMING_V3, C.NS_TEST_V3, C.NS_STRESS_V3})
        for d, old in ((C.P3B_DATA,C.P3_DATA),(C.P3B_REPORTS,C.P3_REPORTS),
                       (C.P3B_DECISIONS,C.P3_DECISIONS)):
            self.assertNotEqual(d,old)

if __name__=="__main__":unittest.main()
