"""Sensitivity for the same refly policy when a paid route may be flown again."""
from copy import deepcopy
import numpy as np
import config as C
from scene import LOSSES
from compile import compile_scene
from agent import checkpoint, fingerprint, lost_jobs
from baselines import paid_state, blocked_for, exact_choice, verify_extra
from repair import RepairIndex, bits


def repeat_catalogue(sc, paid):
    # A repeat pays full price, has its own trip, raw and processing IDs, and
    # keeps the old camera origin. No old product changes identity.
    alt = deepcopy(sc)
    copied = []
    for old in sc["trips"]:
        if not paid & (1 << old["job"]):
            continue
        parent = len(alt["jobs"])
        trip = len(alt["trips"])
        alt["trips"].append(dict(old, job=parent))
        alt["jobs"].append(dict(sc["jobs"][old["job"]], trip=trip))
        for r, raw in enumerate(sc["raws"]):
            if raw["kind"] != "new" or raw["trip"] != sc["jobs"][old["job"]]["trip"]:
                continue
            new_raw = len(alt["raws"])
            alt["raws"].append(dict(raw, trip=trip))
            copied.append(r)
            prods = []
            for svc, bundle in sc["products"][r]:
                job = len(alt["jobs"])
                alt["jobs"].append(dict(sc["jobs"][bundle[-1]], parent=parent, raw=new_raw))
                prods.append((svc, (parent, job)))
            alt["products"].append(prods)
    for k in ("pos", "vis"):
        alt[k] = np.concatenate([sc[k],sc[k][copied]],axis=0)
    assert len(alt["raws"]) == len(alt["products"]) == len(alt["vis"])
    assert alt["jobs"][:len(sc["jobs"])] == sc["jobs"]
    return alt


def repeat_farm(farm, records):
    refs = {(r["source"],r["policy"]):r for r in records if r["farm"]==farm}
    key = fingerprint(("baselines","reflight"))
    def collect():
        sc, paid, _ = paid_state(farm)
        alt = repeat_catalogue(sc,paid)
        rows = []
        for f in C.DEV_LOSSES:
            source = LOSSES[f]
            assert list(bits(paid)) == refs[source,"c"]["paid_jobs"]
            L = lost_jobs(alt,f)
            K = paid & ~L
            B = blocked_for(alt,paid,L,"c")
            R = compile_scene(alt,[f])
            rec = dict(farm=farm,source=source,verified=False,flights=None,cost100=None,
                       status="catalogue infeasible", new_jobs=[])
            if not R["n_infeasible"]:
                I = RepairIndex(R)
                chosen, info = exact_choice(I,K,B)
                rec.update(status=info["status"])
                if chosen is not None:
                    values = verify_extra(I,K,B,chosen,"c",paid)
                    rec.update(verified=True,**values)
                    rec["repeat_trips"] = sum(j>=len(sc["jobs"]) for j in bits(chosen & I.trips))
            rows.append(rec)
        return rows
    def validate(rows):
        assert [r["source"] for r in rows] == list(C.CAMERAS+C.SERVICES)
        for r in rows:
            a,c = (refs[r["source"],p] for p in ("a","c"))
            def rank(x):
                return (x["flights"],x["cost100"]) if x["verified"] else (float("inf"),float("inf"))
            # A can replay a nominal frame with identical geometry at no extra trip.
            assert rank(a) <= rank(r) <= rank(c)
            assert r["farm"]==farm
            if r["verified"]:
                assert r["historic"]==r["nominal"]==0
    return checkpoint(C.BASE_CACHE,key,f"repeat_{farm:02d}",collect,validate)[0]
