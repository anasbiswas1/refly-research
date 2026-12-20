"""Offline checks of the notebook 16 engine: test parsing, timing projection, decision rule and source copy."""
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import real_plant_env as E

VERBOSE_OK = """test_split (tests.unit.test_common.TestCommon) ... ok
test_run (tests.integration.test_segmentation.TestSegmentation) ... some printed line
ok
test_run (tests.integration.test_opensfm.TestOpenSfM) ... ok

----------------------------------------------------------------------
Ran 3 tests in 412.551s

OK
"""

VERBOSE_FAIL = """test_split (tests.unit.test_common.TestCommon) ... ok
test_run (tests.integration.test_tracking.TestTracking) ... printed
FAIL

======================================================================
FAIL: test_run (tests.integration.test_tracking.TestTracking)
----------------------------------------------------------------------
Traceback (most recent call last):
AssertionError: False is not true

----------------------------------------------------------------------
Ran 2 tests in 10.0s

FAILED (failures=1)
"""


class Engine(unittest.TestCase):
    def test_parse_ok(self):
        p = E.parse_unittest(VERBOSE_OK)
        self.assertEqual((p["ran"], p["verdict"]), (3, "OK"))
        self.assertFalse(any(r["result"] in ("FAIL", "ERROR") for r in p["rows"]))

    def test_parse_fail(self):
        p = E.parse_unittest(VERBOSE_FAIL)
        self.assertEqual((p["ran"], p["verdict"]), (2, "FAILED"))
        self.assertIn(dict(test="tests.integration.test_tracking.TestTracking.test_run", result="FAIL"), p["rows"])

    def test_projection_and_decision(self):
        rows = [dict(processor="gpu", frames=20, ok=True, run_s=30.0), dict(processor="gpu", frames=100, ok=True, run_s=46.0),
                dict(processor="cpu", frames=20, ok=True, run_s=80.0), dict(processor="cpu", frames=100, ok=True, run_s=320.0)]
        p = {x["processor"]: x for x in E.projection(rows)}
        self.assertAlmostEqual(p["gpu"]["seconds_per_frame"], 0.2)
        self.assertAlmostEqual(p["cpu"]["seconds_per_frame"], 3.0)
        self.assertAlmostEqual(p["cpu"]["hours_both_scans"], round(3.0 * 7836 / 3600, 2))
        ok = [dict(ok=True)] * 4
        d = E.decide(ok, dict(passed=True), list(p.values()))
        self.assertTrue(d["go"])
        self.assertEqual(d["best_hours"], p["gpu"]["hours_both_scans"])
        slow = [dict(processor="cpu", seconds_per_frame=5.0, hours_both_scans=10.9)]
        self.assertFalse(E.decide(ok, dict(passed=True), slow)["go"])
        self.assertFalse(E.decide(ok, dict(passed=False), list(p.values()))["go"])
        self.assertFalse(E.decide([dict(ok=False)], dict(passed=True), list(p.values()))["go"])
        failed = E.projection([dict(processor="gpu", frames=20, ok=False, run_s=None)])
        self.assertFalse(E.decide(ok, dict(passed=True), failed)["go"])

    def test_copy_keeps_compiled_opensfm(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src, root, raw = tmp / "src", tmp / "root", tmp / "raw"
            for rel in (".git/HEAD", "docs/index.rst", "main.py", "extractor/mapping/OpenSfM/setup.py",
                        "calibration/camera_8hz/images_calibration/a.png", "calibration/camera_8hz/parameters/ir/k.pkl",
                        "extractor/segmentation/Mask_RCNN/README.md", "tests/integration/data/x.csv"):
                (src / rel).parent.mkdir(parents=True, exist_ok=True)
                (src / rel).write_text("new")
            built = root / "pvextractor/extractor/mapping/OpenSfM/opensfm/pybundle.so"
            built.parent.mkdir(parents=True)
            built.write_text("compiled")
            raw.mkdir()
            for name in E.WEIGHTS:
                (raw / name).write_text("weights")
            old, E.RAW = E.RAW, raw
            try:
                found = E.copy_source(src, root)
            finally:
                E.RAW = old
            target = root / "pvextractor"
            self.assertEqual(found, ["opensfm/pybundle.so"])
            self.assertEqual(built.read_text(), "compiled")
            self.assertFalse((target / "extractor/mapping/OpenSfM/setup.py").exists())
            self.assertFalse((target / ".git").exists() or (target / "docs").exists())
            self.assertFalse((target / "calibration/camera_8hz/images_calibration").exists())
            self.assertTrue((target / "calibration/camera_8hz/parameters/ir/k.pkl").exists())
            self.assertTrue((target / "main.py").exists() and (target / "tests/integration/data/x.csv").exists())
            for name in E.WEIGHTS:
                self.assertTrue((target / "extractor/segmentation/Mask_RCNN" / name).exists())


if __name__ == "__main__":
    unittest.main()
