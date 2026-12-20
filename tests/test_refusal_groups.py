"""Checks of the refusal groups on fixture farms outside every study namespace."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config as C
import scale_study as Z
import sensitivity as S
import retry_methods as RM
import refusal_groups as G
from scene import seed_of, LOSSES
from agent import lost_jobs
from baselines import blocked_for

FIXTURE = "refly3-groups-fixture"
assert FIXTURE not in Z.USED and FIXTURE not in (Z.NAMESPACE, Z.FIXTURE)


def fixture(size, retention, assignment="balanced"):
    spec = dict(farm=0, stratum=0, rep=0, size=size, retention=retention, assignment=assignment,
                seeds={k: seed_of(FIXTURE, size, retention, assignment, k) for k in C.P3_STREAMS})
    sc, paid, missing = Z.scene_for(spec)
    assert paid is not None, spec
    return sc, paid


def state(sc, paid, source):
    f = LOSSES.index(source)
    loss = lost_jobs(sc, f)
    K, B = paid & ~loss, blocked_for(sc, paid, loss, "a")
    return f, K, B


def run(fn, sc, paid, f, method):
    notes = []
    fn(sc, paid, f, method, lambda kind, value: notes.append((kind, value)))
    return notes


CASES = [(256, .25), (256, .75), (512, .25)]


class Groups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.farms = [fixture(n, r) for n, r in CASES]

    def test_disjoint_search(self):
        sets = [frozenset({1, 2}), frozenset({2, 3}), frozenset({4}), frozenset({1}), frozenset({3}), frozenset({5})]
        greedy = G.find_group(list(enumerate(sets)))
        # Smallest first: {4}, {1}, {3}, {5}; both two-trip sets then clash.
        self.assertEqual(greedy, [2, 3, 4, 5])
        hard = [frozenset({1, 2}), frozenset({3, 4}), frozenset({1, 3}), frozenset({2, 4})]
        # Smallest-first keeps {1,2} and {3,4}; a third disjoint set does not exist.
        self.assertEqual(G.find_group(list(enumerate(hard)), 3), [0, 1])
        self.assertIsNone(G.search_disjoint(hard, 3))
        trap = [frozenset({1}), frozenset({1, 2, 3}), frozenset({2, 4}), frozenset({3, 5}), frozenset({6, 1})]
        found = G.search_disjoint(trap, 3)
        self.assertIsNotNone(found)
        chosen = [trap[i] for i in found]
        self.assertTrue(all(not a & b for k, a in enumerate(chosen) for b in chosen[k + 1:]))

    def test_group_is_a_lower_bound(self):
        seen = 0
        for sc, paid in self.farms:
            trips = {t["job"] for t in sc["trips"]}
            for source in C.SERVICES:
                f, K, B = state(sc, paid, source)
                P = RM.compile_remaining(sc, f, K, B)
                if P["n_infeasible"]:
                    continue
                group = G.find_group(G.supports(P, trips, K), C.MAX_NEW_FLIGHTS + 1)
                rows, empty = S.panels(sc, paid, f, "a")
                count = S.optimize(S.projected(rows, trips), trips, {j: 1 for j in trips})["value"]
                self.assertLessEqual(len(group), count)
                if group:
                    self.assertTrue(G.check_group(sc, f, K, B, group))
                    seen += 1
        self.assertGreater(seen, 0)

    def test_check_rejects_wrong_groups(self):
        tested = 0
        for sc, paid in self.farms:
            trips = {t["job"] for t in sc["trips"]}
            for source in C.SERVICES:
                f, K, B = state(sc, paid, source)
                P = RM.compile_remaining(sc, f, K, B)
                items = G.supports(P, trips, K)
                group = G.find_group(items)
                if len(group) < 2:
                    continue
                support = dict(items)
                clash = next((p for p, s in items if p not in group and s & support[group[0]]), None)
                if clash is not None:
                    self.assertFalse(G.check_group(sc, f, K, B, sorted(group + [clash])))
                needing = {p for p, _ in items}
                easy = next((i for i in range(sc["n"]) if i not in needing and i not in P["impossible"]), None)
                if easy is not None:
                    self.assertFalse(G.check_group(sc, f, K, B, sorted(group + [easy])))
                tested += 1
        self.assertGreater(tested, 0)

    def test_same_answers_and_certificates(self):
        refusals = 0
        for sc, paid in self.farms:
            for source in C.SERVICES:
                f = LOSSES.index(source)
                for method in ("a", "scan"):
                    old = [x for x in run(RM.search, sc, paid, f, method)]
                    new = run(G.search, sc, paid, f, method)
                    self.assertEqual(old, [x for x in new if x[0] != "certificate"])
                    certs = [v for k, v in new if k == "certificate"]
                    proof = [v for k, v in new if k == "proof"][-1]
                    if proof["result"] == "refused":
                        self.assertEqual(len(certs), 1)
                        self.assertEqual(new[-2][0], "certificate")
                        refusals += 1
                        if certs[0]["kind"] == "group":
                            _, K, B = state(sc, paid, source)
                            self.assertGreater(len(certs[0]["panels"]), C.MAX_NEW_FLIGHTS)
                            self.assertTrue(G.check_group(sc, f, K, B, certs[0]["panels"]))
                    else:
                        self.assertEqual(certs, [])
        self.assertGreater(refusals, 0)
        self.assertEqual(RM.raw_tier.__module__, "pilot_methods")
        self.assertEqual(RM.compile_remaining.__module__, "retry_methods")


if __name__ == "__main__":
    unittest.main()
