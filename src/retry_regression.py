"""Replay six old cost searches outside the fresh timing study."""
import json
import numpy as np
import pandas as pd
import config as C
from agent import digest, lost_jobs, save_text
from baselines import blocked_for
from pilot_methods import binary
from pilot_scene import validated, verify_plan, design as prior_design
from retry_engine import contract, identity, inputs, filehash, timed
from repair import mask
from scene import LOSSES


def previous():
    # Identify the committed input directly when several pilot results exist.
    committed = "cbef97e8cc2350ad27155e5f02601dc684c1fef7fc67a89a7f25caff54234dbc"
    # Use the original Colab version when present. An offline reproduction
    # can use an earlier run of exactly the same measurement contract.
    folders = sorted(C.P3_REPORTS.glob("*/decision.json"))
    choices = []
    for path in folders:
        d = json.loads(path.read_text())
        if (d["namespace"] == C.NS_TIMING_V3 and d["attempts"] == 992
                and d["contract"] == "58b77c05e54ef88773fe370cb17cc313b5a6c808f54796b51ba484cef8319d6c"):
            assert path.parent.name == d["version"]
            choices.append((d["version"] != committed, path.parent, d["contract"]))
    assert choices, "The original 03 measurement contract is missing."
    _, folder, original_contract = min(choices)
    hashes = json.loads((folder/"checksums.json").read_text())
    for name in ("decision.json", "runs.csv", "inputs.json", "manifest.json"):
        assert filehash(folder/name) == hashes[name], name
    plan = json.loads((folder/"manifest.json").read_text())
    assert digest(plan) == original_contract
    assert plan["farms"] == list(prior_design())
    return folder


def regress():
    origin = previous()
    state = json.loads((origin/"inputs.json").read_text())
    old = pd.read_csv(origin/"runs.csv").set_index("uid")
    key = digest([contract(), origin.name, identity(), filehash(C.SRC / "retry_regression.py")])
    folder = C.P3B_DATA/"regressions"/key
    results = []
    for i, src, method in C.P3B_REGRESSION:
        uid = f"{i:02d}_{src}_{method}_0"
        path = folder/(uid+".json")
        if path.exists():
            cached = json.loads(path.read_text())
            row = cached["record"]
            assert digest(row) == cached["hash"] and row["uid"] == uid and row["key"] == key
            results.append(row)
            continue
        head = state[i]
        assert head["spec"] == list(prior_design())[i]["spec"]
        sc = validated(head["spec"])
        paid = int(head["paid"])
        assert verify_plan(sc, 0, paid)
        f = LOSSES.index(src)
        result = timed(sc,paid,f,method)
        valid = [x["value"] for x in result["trace"] if x["kind"] == "valid"]
        proof = [x["value"] for x in result["trace"] if x["kind"] == "proof"]
        assert not proof or (valid and proof[-1]["result"] == "optimal")
        score = (valid[-1]["flights"],valid[-1]["cost100"]) if valid else (None,None)
        matched_input = inputs(sc,paid) == head["input"]
        ref = old.loc[f"{i:02d}_{src}_binary_0"]
        if method == "a" and matched_input and ref.status == "optimal":
            expected = (int(ref.flights), int(ref.cost100))
            reference = "stored binary"
        else:
            # b has a more restrictive action set. Never use a's optimum for b.
            lost = lost_jobs(sc,f)
            keep = paid & ~lost
            blocked = blocked_for(sc,paid,lost,method)
            record = binary(sc,f,keep,blocked)
            assert record["mip_status"] != "infeasible", uid
            expected = (None,None)
            if record["mip_status"] == "optimal":
                expected = record["mip_trips"],record["mip_cost"]
                assert verify_plan(sc,f,keep | mask(record["mip_jobs"]))
            reference = "fresh binary with same policy"
        if expected[0] is not None and valid:
            assert score >= expected, uid
            if proof:
                assert score == expected, (uid, score, expected)
        ok = bool(proof) and expected[0] is not None and score == expected
        row = dict(uid=uid, key=key, prior=origin.name, same_input=matched_input,
                   prior_cost100=int(old.loc[uid,"cost100"]), flights=score[0], cost100=score[1],
                   proved=bool(proof), reference=reference, reference_flights=expected[0],
                   reference_cost100=expected[1], checked=ok)
        results.append(row)
        if ok:
            save_text(path,json.dumps(dict(record=row,hash=digest(row)),allow_nan=False))
    return pd.DataFrame(results)


if __name__ == "__main__":
    print(regress().to_json(orient="records"))
