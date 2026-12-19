"""Synthetic table and integrity checks. No generated study scenes."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
import pandas as pd
import config as C
import study_design as design
import study_analysis as analysis
import study_freeze as freeze


def records():
    order = design.schedule()
    df = order.copy()
    df["input"] = "synthetic-table-" + df.farm.astype(str)
    df["affected"] = True
    df["start_failed"] = df["censored"] = False
    df["solved"] = True
    df["proved"] = ~df.method.isin(["d","multi"])
    df["flights"] = df.method.eq("c").astype(float)
    df["cost100"] = np.where(df.method.eq("c"),500.,100.)
    df["deadline"] = C.P4_SECONDS
    df["status"] = np.where(df.proved,"optimal","verified")
    df["first_s"] = 0.125
    df["proof_s"] = np.where(df.proved,0.25,np.nan)
    return order,df


class Study(unittest.TestCase):
    def test_balance(self):
        order = design.schedule()
        self.assertEqual(len(order),7056)
        self.assertEqual(order.groupby("stratum").farm.nunique().tolist(),[18]*8)
        self.assertEqual(order[order.method.eq("a") & order.source.isin(C.SERVICES)].shape[0],432)
        self.assertEqual(order[order.method.eq("a") & order.source.isin(C.CAMERAS)].shape[0],576)
        bad = order.copy()
        bad["position"] = (bad.position + bad.farm) % len(C.P4_METHODS)
        with self.assertRaises(AssertionError):
            design.check_order(bad)

    def test_full_analysis_on_artificial_rows(self):
        order,df = records()
        pairs,farms,t,claims = analysis.analyse(df,order)
        self.assertEqual(len(farms),C.P4_N)
        self.assertTrue(all(claims.values()))
        self.assertEqual(t.estimate.tolist(),[1.,4.,0.,0.,1.,4.])
        self.assertTrue(t.undefined.eq(0).all())
        self.assertEqual(int(t.iloc[0].denominator),432)
        self.assertTrue(pairs.loc[pairs.right.eq("c"),"budget_gain"].eq(1).all())
        # More flights can still be cheaper.
        df.loc[df.method.eq("c"),"cost100"] = 50
        table = analysis.bootstrap(analysis.endpoints(analysis.comparisons(df)),draws=12)
        self.assertLess(table.loc[table.metric.eq("cost"),"low"].item(),0)
        self.assertFalse(analysis.claims(table)["joint_verified_savings"])
        table.loc[table.metric.eq("cost"),"low"] = 0
        self.assertFalse(analysis.claims(table)["joint_verified_savings"])

    def test_failures_and_greedy(self):
        order,df = records()
        def remove(which,status):
            df.loc[which,["flights","cost100","first_s","proof_s"]] = np.nan
            df.loc[which,["solved","proved"]] = False
            df.loc[which,"status"] = status
            df.loc[which,"censored"] = status=="censored"
        first = df.farm.eq(0)
        remove(first & df.source.eq("P0") & df.method.eq("d"),"greedy refusal")
        remove(first & df.source.eq("P1") & df.method.eq("d"),"censored")
        df.loc[first & df.source.eq("P2") & df.method.eq("d"),"flights"] = 1
        remove(first & df.source.eq("P1") & df.method.eq("c"),"censored")
        invalid = df.farm.eq(1)
        remove(invalid,"start failure")
        df["affected"] = df.affected.astype("boolean")
        df.loc[invalid,"affected"] = pd.NA
        df.loc[invalid,"start_failed"] = True
        frame = analysis.prepare(df,order)
        pairs = analysis.comparisons(frame)
        d = pairs[(pairs.left=="a") & (pairs.right=="d")]
        self.assertEqual([int(d[k].sum()) for k in ["heuristic_refusal","timeout_no_plan",
                                                      "extra_flights","disadvantage"]],[1,1,1,3])
        self.assertTrue(d.loc[d.no_plan,"cost100_saved"].isna().all())
        t = analysis.endpoints(pairs)
        self.assertEqual(int(t.scheduled.sum()),432)
        self.assertEqual(int(t.available.sum()),429)
        self.assertEqual(int(t.matched.sum()),428)
        self.assertEqual(int(t.completion.sum()),1)

    def test_open_price(self):
        order,df = records()
        m = df.method.eq("a") & df.source.eq("P1")
        df.loc[m,"status"] = "verified"
        df.loc[m,"proved"] = False
        df.loc[m,"proof_s"] = np.nan
        df.loc[m,"censored"] = True
        t = analysis.endpoints(analysis.comparisons(analysis.prepare(df,order)))
        self.assertEqual(int(t.matched.sum()),432)
        self.assertEqual(int(t.optimal.sum()),288)

    def test_undefined_and_pooled_values(self):
        t = pd.DataFrame(dict(farm=[0,1],stratum=[0,0],scheduled=[3,3],matched=[1,3],
            flights=[2,0],cost100=[100,0],completion=[0,0],available=[2,3],
            disadvantage=[0,1],optimal=[0,0],optimal_flights=[0,0],optimal_cost100=[0,0]))
        s = analysis.bootstrap(t,draws=100).set_index("metric")
        self.assertEqual(s.loc["flights","estimate"],0.5)
        self.assertEqual(s.loc["proved_flights","undefined"],100)
        self.assertTrue(np.isnan(s.loc["proved_flights","estimate"]))
        t[["matched","flights","cost100","available","disadvantage"]] = 0
        self.assertFalse(any(analysis.claims(analysis.bootstrap(t,draws=10)).values()))

    def test_invalid_input(self):
        order,df = records()
        with self.assertRaises(AssertionError):
            analysis.prepare(df.iloc[1:],order)
        bad = df.copy()
        bad.loc[0,"input"] = "different"
        with self.assertRaises(AssertionError):
            analysis.prepare(bad,order)
        bad = df.copy()
        bad.loc[0,"first_s"] = C.P4_SECONDS+0.01
        with self.assertRaises(AssertionError):
            analysis.prepare(bad,order)
        bad = df.copy()
        bad.loc[bad.proved,"proof_s"] = 0.01
        with self.assertRaises(AssertionError):
            analysis.prepare(bad,order)
        bad = df.copy()
        bad.loc[df.method=="binary","cost100"] = 99
        with self.assertRaises(AssertionError):
            analysis.comparisons(bad)

    def test_refuse_edited_record(self):
        with TemporaryDirectory() as path:
            file = Path(path)/"test.json"
            freeze.save_locked(file,"original")
            freeze.save_locked(file,"original")
            with self.assertRaises(AssertionError):
                freeze.save_locked(file,"different")
            self.assertEqual(file.read_text(),"original")


if __name__ == "__main__":
    unittest.main()
