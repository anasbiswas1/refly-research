"""Action sets, refusal handling, independent prices and paired denominators."""
import json, unittest, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pandas as pd
import config as C
from scene import LOSSES
from compile import compile_scene
from repair import RepairIndex, bits, mask
from agent import response_scene, lost_jobs, checkpoint, fingerprint
from milp import direct_milp
from baselines import (blocked_for, greedy_repair, paid_state, origin, exact_choice)
from summaries import paired, budgets

class Policies(unittest.TestCase):
    def test_01_masks(self):
        # 0 is a paid trip, 1 its paid product, 2 a second processing choice,
        # 3 a historic replay, 4 an unflown trip, 5 its child.
        sc = {"jobs":[dict(kind="trip"),dict(kind="proc",parent=0),
                      dict(kind="proc",parent=0),dict(kind="proc",parent=-1),
                      dict(kind="trip"),dict(kind="proc",parent=4)]}
        paid = mask([0,1])
        for loss in (0,mask([1])):
            for p, disabled in {"a":[], "b":[3], "c":[2,3], "d":[]}.items():
                self.assertEqual(blocked_for(sc,paid,loss,p), loss | mask(disabled))
        self.assertEqual([origin(x,paid) for x in sc["jobs"]],
                         ["flight","nominal","nominal","historic","flight","fresh"])

    def test_02_replay_and_limits(self):
        I = response_scene("P0")
        self.assertEqual(greedy_repair(I,0,0,0),1)
        self.assertEqual(greedy_repair(I,2,1,0),4)
        self.assertIsNone(greedy_repair(I,0,1,0))
        self.assertEqual(greedy_repair(I,1,0,0),0)
        I = response_scene("P0",split=True)
        self.assertIsNone(greedy_repair(I,0,1,1))
        pick, info = exact_choice(I,0,1)
        self.assertEqual(info["tier"],2)
        self.assertEqual((pick & I.trips).bit_count(),2)
        self.assertEqual((greedy_repair(I,0,1,2) & I.trips).bit_count(),2)
        pick, info = exact_choice(I,0,1 | I.trips)
        self.assertIsNone(pick)
        self.assertEqual(info["status"],"catalogue infeasible")
        self.assertTrue(info["empty_rows"])

    def test_03_denominators(self):
        def row(j,k):
            return dict(farm=0,verified=j is not None,flights=j,cost100=k)
        pairs = [{"a":row(0,100),"c":row(1,200)},{"a":row(2,500),"c":row(None,None)},
                 {"a":row(None,None),"c":row(None,None)}]
        t = paired(pairs,"a","c")
        self.assertEqual((t["matched"],t["policy_only"],t["neither"]),(1,1,1))
        self.assertEqual((t["mean_flights_saved"],t["mean_cost_saved"]),(1,1))
        self.assertEqual(t["sum_extra_budgets"],2)
        self.assertIsNone(paired(pairs[1:],"a","c")["mean_cost_saved"])

    def test_unresolved_extension(self):
        import extension_retry as ex
        events = [dict(farm=0,source="P0",cause="service",policy=p,status="more than two required",
                       extended_kind=k,extended_flights=f,extended_cost100=c)
                  for p,k,f,c in [("a","optimal",3,500),("c","limit",None,None)]]
        t = {"extended_savings":pd.DataFrame([dict(cause="service",policy="a",comparator="c",events=1)])}
        x = ex.reconcile(t,events)["extended_savings"].iloc[0]
        self.assertEqual((x.unresolved_events,x.policy_only,x.matched),(1,0,0))
        events[1].update(extended_kind="optimal",extended_flights=4,extended_cost100=600)
        x = ex.reconcile(t,events)["extended_savings"].iloc[0]
        self.assertEqual((x.unresolved_events,x.sum_flights_saved,x.matched),(0,1,1))

    def test_04_reports(self):
        r = pd.read_csv(C.TABLES["decisions"])
        cnt = pd.read_csv(C.TABLES["counts"])
        self.assertEqual(len(r), C.DEV_FARMS*len(C.DEV_LOSSES)*len(C.POLICIES))
        self.assertFalse(r.duplicated(["farm","source","policy"]).any())
        for col in ("paid_jobs","kept_jobs","sunk100","shared"):
            self.assertTrue(r.groupby(["farm","source"])[col].nunique().eq(1).all())
        self.assertTrue(r.loc[~r.verified,["flights","cost100"]].isna().all().all())
        self.assertTrue((cnt.zero+cnt.one+cnt.two+cnt.above_two_proved+cnt.impossible+cnt.greedy_refusal==cnt.n).all())
        self.assertTrue((r.loc[r.verified & r.policy.isin(["b","c"]),"historic"]==0).all())
        self.assertTrue((r.loc[r.verified & (r.policy=="c"),"nominal"]==0).all())
        x = pd.read_csv(C.TABLES["mechanism"])
        self.assertTrue((x.historic_budget_gain+x.nominal_budget_gain == x.gain_a_c).all())
        self.assertTrue((x[["historic_budget_gain","nominal_budget_gain"]] >= 0).all().all())

    def test_05_restricted_reference(self):
        # One entire farm. Compare each new exact action set against the raw-pair model.
        farm = 0
        sc, paid, _ = paid_state(farm)
        log = pd.read_csv(C.TABLES["decisions"])
        key = fingerprint(("baselines","summaries"))
        for f in C.DEV_LOSSES:
            loss = lost_jobs(sc,f)
            K = paid & ~loss
            for p in ("b","c"):
                source = LOSSES[f]
                event = log[(log.farm==farm)&(log.source==source)&(log.policy==p)].iloc[0]
                B = blocked_for(sc,paid,loss,p)
                def match(z):
                    if event.verified:
                        self.assertEqual(z["mip_status"],"optimal")
                        self.assertEqual((z["mip_trips"],z["mip_cost"]),(event.flights,event.cost100))
                    else:
                        self.assertEqual(z["mip_status"],"infeasible")
                checkpoint(C.BASE_CACHE,key,f"reference_{farm}_{f}_{p}",
                           lambda:direct_milp(sc,f,K,B,seconds=C.EXTENDED_SECONDS),match)

if __name__ == "__main__":
    unittest.main()
