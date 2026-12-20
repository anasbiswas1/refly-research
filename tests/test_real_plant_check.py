"""Offline checks of notebook 16b: image comparison and the amended decision rule."""
import sys
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
import cv2
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import real_plant_check as K

D16 = dict(reasons=["PV Hawk's own tests did not all pass in the container"], best_hours=1.0, limit_hours=8.0)
FILES_OK = [dict(file=n, equal=True, differences=0, first="") for n in
            ("exif_overrides.json", "camera_models_overrides.json", "config.yaml", "selected_images.avi")]


class Check(unittest.TestCase):
    def test_compare_and_decide(self):
        rng = np.random.default_rng(3)
        with tempfile.TemporaryDirectory() as tmp:
            out, truth = Path(tmp) / "out", Path(tmp) / "truth"
            for d in (out, truth):
                (d / "images").mkdir(parents=True)
            img = rng.integers(0, 256, (64, 80, 3), dtype=np.uint8)
            near = img.copy()
            near[0, 0, 0] = np.uint8((int(near[0, 0, 0]) + 1) % 256)
            cv2.imwrite(str(truth / "images" / "frame_000000.png"), img)
            for name, a, b in (("frame_000000.jpg", img, near), ("frame_000001.jpg", img, img)):
                cv2.imwrite(str(truth / "images" / name), a, [cv2.IMWRITE_JPEG_QUALITY, 100])
                cv2.imwrite(str(out / "images" / name), b, [cv2.IMWRITE_JPEG_QUALITY, 100])
            names, rows = K.compare_images(out, truth)
            self.assertTrue(names["same_names"])
            self.assertEqual(len(rows), 2)
            same = [r for r in rows if r["image"] == "frame_000001.jpg"][0]
            self.assertTrue(same["same_bytes"] and same["max_diff"] == 0 and same["psnr"] == math.inf)
            d = K.decide(names, rows, FILES_OK, D16)
            self.assertTrue(d["go"], d)
            self.assertFalse(K.decide(names, rows, FILES_OK[:2] + [dict(FILES_OK[2], equal=False)] + FILES_OK[3:], D16)["go"])
            low = [dict(rows[0], psnr=20.0)] + rows[1:]
            self.assertFalse(K.decide(names, low, FILES_OK, D16)["go"])
            self.assertFalse(K.decide(dict(names, same_names=False), rows, FILES_OK, D16)["go"])
            slow = dict(D16, reasons=D16["reasons"] + ["the projected detector time is 9.0 h, above 8 h"])
            self.assertFalse(K.decide(names, rows, FILES_OK, slow)["go"])

    def test_explained_and_runner(self):
        names = dict(same_names=True)
        ok = [dict(shape_ok=True, same_bytes=True, psnr=math.inf), dict(shape_ok=True, same_bytes=False, psnr=45.0)]
        self.assertTrue(K.explained(names, ok))
        self.assertFalse(K.explained(names, ok + [dict(shape_ok=True, same_bytes=False, psnr=30.0)]))
        self.assertFalse(K.explained(dict(same_names=False), ok))
        self.assertFalse(K.explained(names, []))
        self.assertIn("bound.arguments[\"undistort\"] = True", K.OLD_SETTING)
        # The patch must work for calls that pass undistort by position or by name, or leave it out.
        calls = []

        class Capture:
            def get_frame(self, index, preprocess=True, undistort=False, equalize_hist=True):
                calls.append(undistort)

            def get_next_frame(self, preprocess=True, undistort=False, equalize_hist=True):
                return self.get_frame(0, preprocess, undistort, equalize_hist)

        import types
        fake = types.ModuleType("extractor.common")
        fake.Capture = Capture
        code = K.OLD_SETTING.replace("import extractor.common as _common", "_common = fake")
        exec(code, {"fake": fake})
        c = Capture()
        c.get_next_frame(True, False, True)
        c.get_frame(3, preprocess=True, undistort=False, equalize_hist=True)
        c.get_frame(3)
        self.assertEqual(calls, [True, True, True])
        self.assertLess(K.RUNNER.index("import os, sys"), K.RUNNER.index("from extractor.mapping import prepare_opensfm"))

    def test_psnr(self):
        a = np.zeros((4, 4), np.uint8)
        b = a.copy()
        b[0, 0] = 16
        self.assertAlmostEqual(K.psnr(a, b), 10 * math.log10(255 ** 2 / 16.0), places=6)


if __name__ == "__main__":
    unittest.main()
