"""Offline checks with boundary records and a separate warm-up fixture."""
import sys
import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import config as C
import confirmation_engine as M
from scene import seed_of,LOSSES
from repair import mask


class Confirmation(unittest.TestCase):
    def test_deadline_semantics(self):
        row = dict(uid="fixture",input="fixture",source=C.SERVICES[0],method="a",
                   elapsed=C.P4_SECONDS,start_failed=False,timeout=True,trace=[
            dict(kind="minimum",t=0.01,value=1),
            dict(kind="valid",t=0.02,value=dict(flights=1,cost100=3000,jobs=[1,2])),
            dict(kind="bound",t=0.03,value=dict(lower100=2500,upper100=3000))])
        head = dict(sources={C.SERVICES[0]:dict(affected=True)})
        M.check_trace(row)
        out = M.snapshot(row,head)
        self.assertEqual((out["lower100"],out["upper100"],out["price_gap100"]),(2500,3000,500))
        self.assertTrue(out["solved"] and out["censored"] and not out["proved"])
        row["trace"].append(dict(kind="proof",t=C.P4_SECONDS+0.001,
                                 value=dict(result="optimal",cost100=3000)))
        with self.assertRaises(AssertionError):
            M.check_trace(row)
        self.assertFalse(M.snapshot(dict(row,trace=row["trace"][:-1]),head)["proved"])
        row["trace"][-1]["t"]=C.P4_SECONDS
        M.check_trace(row)
        self.assertTrue(M.snapshot(row,head)["proved"])

    def test_binary_bound_and_no_plan(self):
        row = dict(uid="fixture",source="P0",method="binary",elapsed=C.P4_SECONDS,
            timeout=True,start_failed=False,trace=[dict(kind="solver",t=0.1,
            value=dict(mip_status="limit",mip_dual_bound=1010101))])
        head = dict(sources={"P0":dict(affected=True)})
        t = M.snapshot(row,head)
        self.assertIsNone(t["lower100"])
        self.assertIsNone(t["cost100"])
        self.assertEqual(t["status"],"censored")
        row.update(timeout=False,elapsed=.20,method="d",trace=[])
        self.assertEqual(M.snapshot(row,head)["status"],"greedy refusal")
        row.update(start_failed=True,elapsed=None)
        M.check_trace(row)
        t = M.snapshot(row,dict(sources={}))
        self.assertIsNone(t["affected"])
        self.assertEqual(t["status"],"start failure")

    def test_partial_resume_and_damage(self):
        task = dict(uid="fixture",source="P0",method="d")
        row = dict(**task,input="i",host="h",start_failed=False,trace=[],elapsed=.1,timeout=False)
        entry = dict(spec=dict(farm=0),runs=[task,dict(task,uid="other")])
        b = dict(key="k",spec=entry["spec"],rows=[row],input="i",host="h",missing=[])
        with TemporaryDirectory() as d:
            path = Path(d)/"block.json"
            M.checkpoint(path,b)
            self.assertEqual(M.restore(path,"k",entry),b)
            with self.assertRaises(AssertionError):
                M.restore(path,"different",entry)
            data = json.loads(path.read_text())
            data["block"]["rows"][0]["elapsed"] = 0.9
            path.write_text(json.dumps(data))
            with self.assertRaises(AssertionError):
                M.restore(path,"k",entry)

    def test_fixture_worker(self):
        spec = dict(size=C.DEV_SIZE,retention=C.CFG["retention"][0],
                    assignment="balanced",seeds={k:seed_of(C.P3_WARM,C.DEV_SIZE,k)
                                                for k in C.P3_STREAMS})
        sc,paid,missing = M.scene_for(spec)
        self.assertFalse(missing)
        source = C.SERVICES[0]
        f = LOSSES.index(source)
        context = M.loss_context(sc,paid,source)
        self.assertEqual(int(context["kept"],16),paid & ~int(context["loss"],16))
        self.assertTrue(int(context["blocked"]["a"],16) & ~int(context["blocked"]["c"],16)==0)
        r = dict(**M.E.timed(sc,paid,f,"a",limit=C.P4_SECONDS),uid="smoke",
                 start_failed=False,method="a",source=source)
        M.check_plan(sc,paid,context,r)
        self.assertTrue(r["trace"] or r["timeout"])
        j = next(k for k in range(len(sc["jobs"])) if (paid>>k)&1)
        invalid = dict(r,timeout=True,elapsed=C.P4_SECONDS,trace=[
            dict(kind="valid",t=0.1,value=dict(jobs=[j],cost100=0,flights=0))])
        with self.assertRaises(AssertionError):
            M.check_plan(sc,paid,context,invalid)


if __name__=="__main__":
    unittest.main()
