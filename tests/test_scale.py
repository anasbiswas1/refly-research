"""Small checks of the scale study on fixture farms outside the study namespace."""
import sys
import time
import unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config as C
import scale_study as Z
import scale_report as R
from scene import seed_of, LOSSES


def fixture(size, retention):
    spec = dict(farm=0, stratum=0, rep=0, size=size, retention=retention, assignment="balanced",
                seeds={k: seed_of(Z.FIXTURE, size, retention, k) for k in C.P3_STREAMS})
    return spec, *Z.scene_for(spec)


def collect(sc, paid, source, method):
    trace, start = [], time.perf_counter()
    notify = lambda kind, value: trace.append(dict(kind=kind, t=time.perf_counter() - start, value=value))
    Z.run_method(sc, paid, LOSSES.index(source), method, notify, start + Z.LIMIT)
    elapsed = time.perf_counter() - start
    if elapsed > Z.LIMIT:
        # Same reading as the killable worker: events after the limit are not seen.
        return dict(trace=[x for x in trace if x["t"] <= Z.LIMIT], elapsed=Z.LIMIT, timeout=True)
    return dict(trace=trace, elapsed=elapsed, timeout=False)


class Scale(unittest.TestCase):
    def test_layouts(self):
        for n, (rows, cols) in Z.LAYOUTS.items():
            self.assertEqual(rows * cols, n)
            self.assertEqual(rows % C.CFG["trips"]["block"][0], 0)
            self.assertEqual(cols % C.CFG["trips"]["block"][1], 0)
        self.assertEqual(Z.LAYOUTS[128], C.P3_LAYOUTS[128])
        self.assertEqual(set(C.P3_LAYOUTS), {64, 128})
        spec, sc, paid, missing = fixture(256, .75)
        self.assertEqual(sc["n"], 256)

    def test_design(self):
        farms = Z.design()
        self.assertEqual(len(farms), len(Z.LAYOUTS) * 4 * Z.PER)
        runs = [r for e in farms for r in e["runs"]]
        self.assertEqual(len(runs), len(farms) * 3 * len(Z.METHODS))
        self.assertEqual(len({r["uid"] for r in runs}), len(runs))
        sizes = Counter(e["spec"]["size"] for e in farms)
        self.assertEqual(set(sizes.values()), {4 * Z.PER})
        first = Counter(r["method"] for r in runs if r["position"] == 0)
        self.assertEqual(set(first), set(Z.METHODS))
        self.assertLessEqual(max(first.values()) - min(first.values()), 1)
        self.assertNotIn(Z.NAMESPACE, Z.USED)

    def test_methods_agree(self):
        seen = Counter()
        for retention in (.75, .25):
            spec, sc, paid, missing = fixture(128, retention)
            self.assertIsNotNone(paid)
            for source in C.SERVICES:
                rows = []
                for m in Z.METHODS:
                    row = dict(farm=0, size=128, source=source, method=m, position=0, uid=f"x_{source}_{m}",
                               start_failed=False, **collect(sc, paid, source, m))
                    Z.check_row(sc, paid, row)
                    rows.append(row)
                self.assertEqual(Z.check_withdrawal(rows), [])
                out = Z.outcome(next(r for r in rows if r["method"] == "a"))
                if out[0] != "refused":
                    broken = [dict(r, trace=[dict(x, value=dict(x["value"], cost100=x["value"]["cost100"] + 1))
                                             if x["kind"] in ("valid", "proof") else x for x in r["trace"]])
                              if r["method"] == "a_free" else r for r in rows]
                    self.assertTrue(any("differs" in t or "disagree" in t for t in Z.check_withdrawal(broken)))
                seen["refused" if out[0] == "refused" else "plan"] += 1
        self.assertGreater(seen["plan"], 0)
        self.assertGreater(seen["refused"], 0)

    def test_tamper(self):
        spec, sc, paid, missing = fixture(128, .75)
        row = dict(farm=0, size=128, source="P0", method="a_free", position=0, uid="x", start_failed=False,
                   **collect(sc, paid, "P0", "a_free"))
        valid = next(x for x in row["trace"] if x["kind"] == "valid")
        valid["value"]["cost100"] += 1
        with self.assertRaises(AssertionError):
            Z.check_row(sc, paid, row)

    def test_timeout_and_tables(self):
        spec, sc, paid, missing = fixture(128, .25)
        killed = Z.timed(sc, paid, LOSSES.index("P1"), "binary_free", limit=.05)
        self.assertTrue(killed["timeout"])
        self.assertEqual(killed["elapsed"], .05)
        rows = []
        for source in C.SERVICES:
            for m in Z.METHODS:
                r = Z.timed(sc, paid, LOSSES.index(source), m)
                rows.append(dict(farm=0, size=128, source=source, method=m, position=0,
                                 uid=f"000_{source}_{m}", start_failed=False, **r))
        block = dict(spec=spec, setup_s=0.0, scene=dict(raws=1, trips=1, jobs=1), rows=rows)
        df = R.records([block])
        w = R.withdrawals(df)
        self.assertEqual(len(w), 3)
        self.assertTrue((w.saved.dropna() >= 0).all())
        self.assertTrue((w.greedy_extra.dropna() >= 0).all())
        t2, nl = R.capped_table(df), R.free_table(df, w)
        self.assertEqual(int(t2.withdrawals.iloc[0]), 3)
        self.assertEqual(int(nl.withdrawals.iloc[0]), 3)


if __name__ == "__main__":
    unittest.main()
