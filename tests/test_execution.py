"""Execution checks using only a distinct warm-up scene and artificial records."""
import json, sys, unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
import config as C
import execution_events as E
import execution_report as report
import execution_replay as audit
import execution_stress as S
from execution_planner import plan
from pilot_scene import valid_angle, verify_plan
from confirmation_engine import scene_for
from scene import LOSSES, seed_of
from repair import mask


class Execution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        n,r,a=C.P4_STRATA[0]
        cls.spec=dict(farm=0,stratum=0,rep=0,size=n,retention=r,assignment=a,
                      seeds={k:seed_of(C.P3_WARM,"execution-rehearsal",0,0,k) for k in C.P3_STREAMS})
        cls.sc, cls.paid, missing = scene_for(cls.spec)
        assert not missing
        cls.world = E.World(cls.sc,cls.paid,S.HEIGHT)
        cls.seed=cls.spec["seeds"]["outcomes"]
        cls.trip = next(t["job"] for t in cls.sc["trips"] if not cls.paid>>t["job"]&1)
        cls.child = next(i for i,q in enumerate(cls.sc["jobs"]) if q["parent"]==cls.trip)
        cls.task = next(S.tasks(cls.spec))

    def test_invalid_receipts(self):
        sc,j=self.sc,self.trip
        ticket=E.ticket(sc,"fixture",1,j)
        receipt=dict(ticket,ok=True)
        for bad in (dict(version=0),dict(camera=-1),dict(identity="fake"),dict(episode="x"),
                    dict(job=self.child),dict(cost100=-1),dict(ok=1)):
            with self.assertRaises(AssertionError):
                E.accept(sc,dict(receipt,**bad),ticket,1,0,0,0,2)
        for args in [(2,0,0,0,2),(1,0,0,1<<j,2),(1,0,0,0,0)]:
            with self.assertRaises(AssertionError):
                E.accept(sc,receipt,ticket,*args)

    def test_missing_parent_and_blocked_service(self):
        sc,j=self.sc,self.child
        t=E.ticket(sc,"fixture",1,j)
        for k,b in ((0,0),(1<<self.trip,1<<j)):
            with self.assertRaises(AssertionError):
                E.accept(sc,dict(t,ok=True),t,1,k,b,0,2)

    def test_attempted_flight_and_failed_processor(self):
        k,b,left=0,0,2
        sc,j=self.sc,self.trip
        t=E.ticket(sc,"fixture",1,j)
        k,b,left=E.accept(sc,dict(t,ok=False),t,1,k,b,0,left)
        self.assertEqual((k,left),(0,1))
        self.assertTrue((b>>j&1) and (b>>self.child&1))
        t=E.ticket(sc,"fixture",1,self.child)
        k,b,left=E.accept(sc,dict(t,ok=False),t,1,1<<j,0,0,1)
        self.assertEqual((k,b,left),(1<<j,1<<self.child,1))
        other=next(i for i,q in enumerate(sc["jobs"]) if q["raw"]==sc["jobs"][self.child]["raw"] and i!=self.child)
        t=E.ticket(sc,"fixture",1,other)
        k,b,left=E.accept(sc,dict(t,ok=True),t,1,k,b,1<<self.child,1)
        self.assertTrue(k>>other&1)

    def test_angle_repeated_raw_and_camera(self):
        degrees=np.array([19.99,20,75,75.01])
        rays=np.c_[np.cos(np.radians(degrees)),np.sin(np.radians(degrees)),np.zeros(4)]
        x=np.tile([1.,0.,0.],(4,1))
        np.testing.assert_array_equal(valid_angle(x,rays),[False,True,True,False])
        sc=dict(n=1,centre=np.zeros((1,3)),jobs=[],raws=[dict(cam=0)],pos=x[:1],
                check_vis=np.ones((1,1),bool),products=[[(0,()),(1,())]])
        self.assertFalse(verify_plan(sc,0,0))
        sc.update(raws=[dict(cam=0),dict(cam=0)],pos=np.stack([x[0],rays[1]]),
                  check_vis=np.ones((2,1),bool),products=[[(0,())],[(1,())]])
        self.assertFalse(verify_plan(sc,0,0))
        sc["raws"][1]["cam"]=1
        self.assertTrue(verify_plan(sc,0,0))

    def test_impossible_panel_and_budget(self):
        sc=self.sc
        vis=sc["vis"].copy()
        vis[:,0]=False
        changed=dict(sc,vis=vis,check_vis=vis.copy())
        f=LOSSES.index("P0")
        key,k,b=E.initial(self.world,"P0","a",False)
        self.assertEqual(plan(changed,f,k,b,2,"a")["status"],"empty_panel")
        key,k,b=E.initial(self.world,"P0","c",False)
        for limit in (0,1,2):
            p=plan(sc,f,k,b,limit,"c")
            self.assertEqual(p["status"]=="over_budget",limit<2)
            if limit==2:
                self.assertEqual(p["tier"],2)

    def test_screen_and_registry(self):
        self.assertGreater(self.world.removed,0)
        pre=[i for i,q in enumerate(self.sc["raws"]) if q["kind"]=="hist"
             or self.paid>>self.sc["trips"][q["trip"]]["job"]&1]
        np.testing.assert_array_equal(self.world.maps[True]["vis"][pre],self.sc["vis"][pre])
        rev=("P0","P1")
        view=self.world.view((False,rev))
        self.assertTrue(all(s==2 for prods in view["products"] for s,jobs in prods))
        t=next(t for t in S.tasks(self.spec) if t["scenario"]=="registry")
        rec=E.episode(self.world,t,self.seed)
        self.assertTrue(audit.replay(self.world,t,self.seed,rec))
        self.assertTrue(rec["row"]["changed"])
        self.assertEqual(rec["receipts"][0]["checked_version"],2)
        rec["receipts"][0]["checked_version"]=1
        with self.assertRaises(ValueError):
            audit.replay(self.world,t,self.seed,rec)

    def test_replay_and_charges(self):
        rec=E.episode(self.world,self.task,self.seed)
        self.assertTrue(audit.replay(self.world,self.task,self.seed,rec))
        self.assertTrue(rec["receipts"])
        self.assertEqual(rec["row"]["cost100"],sum(r["cost100"] for r in rec["receipts"]))
        for mutation in ("no charge","duplicate","false outcome","bad final","wrong stop"):
            x=deepcopy(rec)
            if mutation=="no charge": x["row"]["cost100"]-=1
            if mutation=="duplicate": x["receipts"].append(x["receipts"][0])
            if mutation=="false outcome": x["receipts"][0]["ok"]=not x["receipts"][0]["ok"]
            if mutation=="bad final": x["final"]["kept"]="invalid"
            if mutation=="wrong stop": x["row"]["complete"]=not x["row"]["complete"]
            with self.assertRaises(ValueError):
                audit.replay(self.world,self.task,self.seed,x)

    def test_shared_action_draws(self):
        q=self.sc["jobs"][self.child]
        self.assertEqual(len({E.succeeded(self.seed,"P0",0,"outage",j,q) for j in range(20)}),1)
        self.assertEqual(len({E.succeeded(self.seed,"P0",0,s,self.child,q)
                             for s in ("independent","registry","occluder")}),1)
        self.assertNotEqual(E.draw(self.seed,"P0",0,"job",5,1),E.draw(self.seed,"P0",0,"job",5,2))

    def test_no_start_and_checkpoint(self):
        rows=[E.episode(None,t,self.seed) for t in S.tasks(self.spec)]
        for t,r in zip(S.tasks(self.spec),rows):
            self.assertTrue(audit.replay(None,t,self.seed,r))
        b=dict(spec=self.spec,paid=None,missing=[0],episodes=rows)
        with TemporaryDirectory() as d, patch.object(S,"STORE",Path(d)), patch.object(S,"run_farm",return_value=b) as worker:
            self.assertFalse(S.checkpoint(self.spec,"fixture")[1])
            self.assertTrue(S.checkpoint(self.spec,"fixture")[1])
            self.assertEqual(worker.call_count,1)
            p=next(Path(d).glob("*/*.json"))
            saved=json.loads(p.read_text())
            saved["block"]["episodes"][0]["row"]["cost100"]=123
            p.write_text(json.dumps(saved))
            with self.assertRaises(AssertionError):
                S.checkpoint(self.spec,"fixture")

    def test_zero_denominator(self):
        rows=[]
        per=C.P4_STRESS_N//len(C.P4_STRATA)
        for i in range(C.P4_STRESS_N):
            for t in S.tasks(dict(farm=i,stratum=i//per)):
                rows.append(E.episode(None,t,self.seed)["row"])
        tables,_=report.summarize(rows)
        e=tables["estimates"]
        no=e[e.metric.eq("cost_saved")]
        self.assertTrue(no.estimate.isna().all() and no.undefined.eq(C.P3_DRAWS).all())
        with self.assertRaises(AssertionError):
            report.summarize(rows[:-1])

if __name__=="__main__":
    unittest.main()
