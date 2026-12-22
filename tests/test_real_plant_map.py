"""Offline checks of the notebook 17 engine: PV Hawk configuration, step order, archives and resuming."""
import sys
import json
import math
import tempfile
import unittest
import zipfile
from pathlib import Path
import numpy as np
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import real_plant_env as E
import real_plant_map as M


class Map(unittest.TestCase):
    def test_config_follows_pv_hawk_documentation(self):
        cfg = yaml.safe_load(M.config_text("single_rows", M.OPENSFM))
        g = cfg["groups"][0]
        self.assertEqual((g["name"], g["cam_params_dir"], g["ir_or_rgb"]), ("single_rows", M.CAM, "ir"))
        self.assertEqual(g["clusters"], [dict(cluster_idx=0, frame_idx_start=0, frame_idx_end=5295)])
        self.assertEqual(g["settings"]["prepare_opensfm"], {"select_frames_mode": "gps_visual"})
        self.assertEqual(g["settings"]["opensfm"], {"matching_gps_distance": 15, "align_method": "orientation_prior",
                                                    "align_orientation_prior": "vertical"})
        self.assertEqual(cfg["tasks"], list(M.OPENSFM))
        order = [t for _, tasks, _, _ in M.STEPS for t in tasks]
        self.assertEqual(order, ["interpolate_gps", "segment_pv_modules", "track_pv_modules",
                                 "compute_pv_module_quadrilaterals", "prepare_opensfm", *M.OPENSFM,
                                 "triangulate_pv_modules", "refine_triangulation"])

    def test_run_archive_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            saved = (M.WORK, M.STORE, E.RAW, dict(E.FRAMES), M.RUN)
            M.WORK, M.STORE, E.RAW = tmp / "work", tmp / "store", tmp / "raw"
            E.FRAMES.update(A=3, B=4)
            E.RAW.mkdir()
            for scan, name in E.SCANS.items():
                with zipfile.ZipFile(E.RAW / name, "w") as z:
                    for i in range(E.FRAMES[scan]):
                        z.writestr(f"splitted/radiometric/frame_{i:06d}.tiff", b"x")
                    z.writestr("splitted/gps/gps.json", "[]")
            calls = []

            def fake(command, log, env):
                cfg = yaml.safe_load((M.WORK / "config.yml").read_text())
                group, tasks = cfg["groups"][0]["name"], cfg["tasks"]
                calls.append((group, tasks[0]))
                step = [s for s in M.STEPS if s[1] == tuple(tasks)][0]
                target = M.WORK / group / step[3]
                if target.suffix:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("{}")
                else:
                    target.mkdir(parents=True, exist_ok=True)
                    (target / "frame_000000.csv").write_text("")
                Path(log).write_text("INFO done\n")
                return 0

            M.RUN = fake
            try:
                first = M.run_all()
                self.assertEqual(len(calls), 2 * len(M.STEPS))
                self.assertEqual([c[0] for c in calls[:len(M.STEPS)]], ["double_rows"] * len(M.STEPS))
                for group, _ in M.GROUPS:
                    for step, *_ in M.STEPS:
                        self.assertTrue(M.done_path(group, step).exists() and M.archive_path(group, step).exists())
                # A new session: local work is gone, everything comes back from the archives without running.
                import shutil
                shutil.rmtree(M.WORK)
                calls.clear()
                second = M.run_all()
                self.assertEqual(calls, [])
                self.assertEqual([r["step"] for r in second], [r["step"] for r in first])
                self.assertTrue((M.WORK / "single_rows" / "mapping" / "module_geolocations_refined.geojson").exists())
                # A failed step stops with its log and leaves no record.
                shutil.rmtree(M.STORE / "done")
                M.RUN = lambda command, log, env: (Path(log).write_text("Traceback: boom\n"), 1)[1]
                with self.assertRaises(RuntimeError):
                    M.run_all()
                self.assertFalse(any((M.STORE / "done").glob("*.json")))
            finally:
                M.WORK, M.STORE, E.RAW, frames, M.RUN = saved
                E.FRAMES.clear()
                E.FRAMES.update(frames)

    def test_gate_and_geometry(self):
        good = dict(scan="A", registered_share=0.9, keyframes_largest=90, keyframes_selected=100, modules_refined=500)
        self.assertTrue(M.gate([good, dict(good, scan="B")])["go"])
        self.assertFalse(M.gate([good, dict(good, scan="B", registered_share=0.5)])["go"])
        self.assertFalse(M.gate([good, dict(good, scan="B", modules_refined=10)])["go"])
        self.assertTrue(np.allclose(M.to_metres([M.LON0, M.LAT0]), [0, 0]))
        east = M.to_metres([M.LON0 + 1e-4, M.LAT0])
        self.assertAlmostEqual(east[0], 1e-4 * 111_320.0 * math.cos(math.radians(M.LAT0)), places=6)
        R = M.rotation([0, 0, math.pi / 2])
        self.assertTrue(np.allclose(R @ [1, 0, 0], [0, 1, 0]))
        self.assertTrue(np.allclose(M.rotation([0, 0, 0]), np.eye(3)))


if __name__ == "__main__":
    unittest.main()
