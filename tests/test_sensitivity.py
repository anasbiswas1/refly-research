"""Small exhaustive comparisons and integrity checks using generated fixtures only."""
import sys
import itertools
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
import config as C
import sensitivity as M
import sensitivity_engine as E
import sensitivity_report as R
from scene import seed_of,LOSSES
from confirmation_engine import scene_for
from retry_engine import inputs

class Sensitivity(unittest.TestCase):
    def test_exhaustive(self):
        rng=np.random.default_rng(C.P3_SEED)
        # Four trips. Jobs 4 through 7 each require their own trip.
        # Jobs 8 and 9 are available now. Some panels need two new images.
        trips=set(range(4))
        for _ in range(96):
            cost=rng.integers(1,300,size=10).tolist()
            rows=[]
            for _ in range(int(rng.integers(1,7))):
                row=set()
                for _ in range(int(rng.integers(1,5))):
                    procs=set(map(int,rng.choice(range(4,10),size=int(rng.integers(1,3)),replace=False)))
                    row.add(tuple(sorted(procs|{j-4 for j in procs if j<8})))
                rows.append(tuple(sorted(row)))
            counts=M.optimize(M.projected(rows,trips),trips,[1]*10)
            bill=M.optimize(rows,trips,cost,counts["value"])
            candidates=[]
            for flags in itertools.product((False,True),repeat=6):
                picked={j+4 for j,bit in enumerate(flags) if bit}
                picked|={j-4 for j in picked if j<8}
                if all(any(picked.issuperset(b) for b in row) for row in rows):
                    candidates.append((len(trips & picked),sum(cost[j] for j in picked)))
            self.assertEqual((counts["value"],bill["value"]),min(candidates))

    def test_shared_job_and_alternative_routes(self):
        rows=(((0,3),(1,4)),((0,3),(1,5)))
        costs=[10,1,5,1,6,6]
        self.assertEqual(M.optimize(rows,{0,1},costs,1)["value"],11)
        self.assertEqual(M.optimize([],{0},costs)["value"],0)

    def test_timeout_is_not_refusal(self):
        with patch.object(M,"milp",return_value=SimpleNamespace(status=1)):
            with self.assertRaises(RuntimeError):
                M.optimize([((0,),)],{0},[1])

    def test_repeat_geometry_and_rights(self):
        n,r,a=C.P4_STRATA[0]
        spec=dict(farm=0,stratum=0,rep=0,size=n,retention=r,assignment=a,
            seeds={k:seed_of(C.P3_WARM,"sensitivity",0,0,k) for k in C.P3_STREAMS})
        sc,paid,missing=scene_for(spec)
        self.assertFalse(missing)
        before=inputs(sc,paid)
        alt,copies=M.expanded(sc,paid)
        self.assertEqual(inputs(sc,paid),before)
        self.assertEqual(set(copies.values()),{t["job"] for t in sc["trips"] if paid>>t["job"]&1})
        self.assertTrue(copies)
        self.assertEqual(len(set(r["uid"] for r in alt["raws"])),len(alt["raws"]))
        self.assertTrue(np.array_equal(alt["vis"],alt["check_vis"]))
        for new,old in copies.items():
            self.assertGreaterEqual(new,len(sc["jobs"]))
            self.assertEqual(alt["jobs"][new]["cost"],sc["jobs"][old]["cost"])
            ot,nt=sc["jobs"][old]["trip"],alt["jobs"][new]["trip"]
            self.assertEqual(sc["trips"][ot]["cam"],alt["trips"][nt]["cam"])
            original=[i for i,r in enumerate(sc["raws"]) if r["kind"]=="new" and r["trip"]==ot]
            duplicate=[i for i,r in enumerate(alt["raws"]) if r["kind"]=="new" and r["trip"]==nt]
            self.assertEqual(len(original),len(duplicate))
            for i,j in zip(original,duplicate):
                self.assertEqual(sc["raws"][i]["cam"],alt["raws"][j]["cam"])
                self.assertTrue(np.array_equal(sc["pos"][i],alt["pos"][j]))
                self.assertTrue(np.array_equal(sc["vis"][i],alt["vis"][j]))
                for svc,(parent,job) in alt["products"][j]:
                    self.assertEqual(parent,new)
                    self.assertEqual(alt["jobs"][job]["raw"],j)
                    self.assertEqual(alt["jobs"][job]["svc"],svc)
        f=LOSSES.index(C.SERVICES[0])
        K,B=M.state(alt,paid,f,"c")
        for j,q in enumerate(alt["jobs"]):
            if not paid>>j&1 and q["kind"]=="proc" and (q["parent"]<0 or paid>>q["parent"]&1):
                self.assertTrue(B>>j&1)
        t=M.solve(alt,paid,f,"c",C.MAX_NEW_FLIGHTS)
        M.check_repeat(alt,paid,f,t)

    def test_infeasible_is_missing(self):
        plan=dict(status="optimal",flights=0,cost100=50)
        missing=dict(status="impossible",flights=None,cost100=None)
        r=R.row(dict(farm=0,stratum=0),"P0",dict(affected=True,a=plan,c=missing),"unlimited")
        self.assertEqual((r["a_only"],r["both"],r["saved100"],r["saved_flights"]),(1,0,None,None))

    def test_separate_lower_fee_can_be_adverse(self):
        a=dict(status="optimal",flights=0,cost100=2000)
        c=dict(status="optimal",flights=1,cost100=2500)
        r=R.row(dict(farm=0,stratum=0),"P0",dict(affected=True,original=dict(a=a,c=c)),"lower_fee")
        self.assertEqual(r["saved100"],500-R.FEE_CHANGE)
        self.assertEqual(r["higher_cost"],1)

if __name__=="__main__":
    unittest.main()
