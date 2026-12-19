"""No pilot instance is generated during fixture tests."""
import unittest,sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
import config as C
from scene import seed_of,LOSSES
from pilot_scene import validated,valid_angle,verify_plan,design
from pilot_methods import compile_scene,nominal_greedy,search
from pilot_engine import timed,read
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
if __name__=="__main__":unittest.main()
