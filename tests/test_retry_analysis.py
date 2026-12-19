import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import pandas as pd
import config as C
from retry_report import at, deadlines, precision
from retry_engine import check_group

class Analysis(unittest.TestCase):
    def test_cutoff(self):
        # No future proof or improved incumbent may leak into a shorter budget.
        r=dict(start_failed=False,source=C.SERVICES[0],method="a",timeout=False,elapsed=7,trace=[
            dict(kind="minimum",t=1,value=1),
            dict(kind="valid",t=2,value=dict(flights=1,cost100=500)),
            dict(kind="valid",t=6,value=dict(flights=1,cost100=400)),
            dict(kind="proof",t=7,value=dict(result="optimal",cost100=400))])
        self.assertIsNone(at(r,1)["flights"])
        self.assertTrue(at(r,2)["censored"])
        self.assertFalse(at(r,5)["proved"])
        self.assertEqual(at(r,5)["cost100"],500)
        self.assertEqual(at(r,7)["cost100"],400)
        r.update(timeout=True,trace=r["trace"][:2])
        self.assertTrue(at(r,30)["solved"])
        self.assertFalse(at(r,30)["proved"])
        r.update(trace=[],elapsed=None,start_failed=True)
        self.assertEqual(at(r,5)["status"],"start failure")

    def test_gate(self):
        df=pd.DataFrame(dict(method=m,deadline=d,cause="service",repeat=0,size=n,start_failed=False,
               proved=(d!=C.P3_DEADLINES[0] or m!="c" or n!=max(C.P3_LAYOUTS)),solved=False,censored=False)
               for d in C.P3_DEADLINES for m in C.P3_METHODS for n in C.P3_LAYOUTS)
        self.assertEqual(deadlines(df)[1],C.P3_DEADLINES[1])
        df.loc[df.method=="c","proved"]=False
        self.assertIsNone(deadlines(df)[1])

    def test_previous_hold_boundary(self):
        # One more large-layout proof moves both rates across their cutoffs.
        df=pd.DataFrame(dict(method=m,deadline=d,cause="service",repeat=0,
            size=n,start_failed=False,proved=True,solved=True,censored=False,k=k)
            for d in C.P3_DEADLINES for m in C.P3_METHODS for n in C.P3_LAYOUTS for k in range(48))
        large=(df.method=="a") & (df["size"]==128)
        df.loc[large & (df.k<5),"proved"]=False
        self.assertIsNone(deadlines(df)[1])
        df.loc[large & (df.k==4) & (df.deadline==C.P3_LIMIT),"proved"]=True
        self.assertEqual(deadlines(df)[1],C.P3_LIMIT)

    def test_cluster_ratio(self):
        df=pd.DataFrame(dict(farm=i,stratum=i//4,cause="service",source=s,rival=m,
                 matched=True,flights_saved=1.,cost_saved=4.,a_only=False,other_only=False,
                 a_solved=True,missed=False,extra_flights=False,timed_out_against_valid=False)
                 for i in range(32) for s in C.SERVICES for m in ("c","d"))
        table,n=precision(df)
        self.assertEqual(n,C.P3_MIN)
        self.assertEqual(list(table.estimate),[1.,4.,0.,0.])
        df["matched"]=False
        df["flights_saved"]=df["cost_saved"]=float("nan")
        self.assertIsNone(precision(df)[1])

    def test_disagreement(self):
        def result(method,price):
            return dict(start_failed=False,method=method,uid="fixture",trace=[
                dict(kind="valid",value=dict(flights=1,cost100=price)),
                dict(kind="proof",value=dict(result="optimal",cost100=price))])
        with self.assertRaises(ValueError):
            check_group([result("a",5),result("binary",6)])

if __name__=="__main__":unittest.main()
