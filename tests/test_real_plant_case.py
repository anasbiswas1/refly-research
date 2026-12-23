"""Offline checks of the notebook 18 engine on a small synthetic plant: projection, joining the two maps, the view
rule, the REFLY case and its plan, service B outlines, and the replay rounds."""
import sys
import csv
import json
import math
import pickle
import tempfile
import unittest
from pathlib import Path
import numpy as np
import cv2
import networkx as nx
from scipy.spatial.transform import Rotation
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import real_plant_map as M
import real_plant_case as K
from repair import bits
from verify import strict_ok

CAMERA = np.array([[768.0, 0, 320], [0, 769.0, 256], [0, 0, 1]])
TILT = math.radians(25)


def plant():
    """Two rows, each two lines of eight modules (1.0 m x 1.65 m), tilted 25 degrees and facing south."""
    n = np.array([0, -math.sin(TILT), math.cos(TILT)])
    u = np.array([1.0, 0, 0])
    v = np.cross(n, u)
    out = []
    for row in range(2):
        for line in range(2):
            for k in range(8):
                c = np.array([k * 1.05, row * 7.0 + line * 1.65 * math.cos(TILT), 1.2 + line * 1.65 * math.sin(TILT)])
                out.append(np.array([c + a * 0.5 * u + b * 0.825 * v for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]))
    return np.array(out)


def look(pos, target):
    fwd = K.unit(np.asarray(target, float) - pos)
    right = K.unit(np.cross(fwd, [0, 0, 1.0]))
    return np.vstack([right, np.cross(fwd, right), fwd])


def flight(back, height, step=0.8):
    """Camera positions along both rows, standing `back` metres south of each row and looking at it."""
    frames = {}
    for row in range(2):
        for x in np.arange(-1.0, 8.5, step):
            pos = np.array([x, row * 7.0 - back, height])
            frames[f"frame_{len(frames):06d}"] = dict(R=look(pos, [x, row * 7.0 + 0.7, 1.5]), centre=pos, K=CAMERA,
                                                      dist=np.zeros(5))
    return frames


def maps(shift_a=(0.3, -0.2, 0.6)):
    corners = plant()
    out = {}
    for group, prefix, frames, move in (("double_rows", "a", flight(8.0, 11.0), np.array(shift_a)),
                                        ("single_rows", "b", flight(1.0, 12.0), np.zeros(3))):
        mods = {f"{prefix}{i:03d}": c + move for i, c in enumerate(corners)}
        for fr in frames.values():
            fr["centre"] = fr["centre"] + move
        ids = sorted(mods)
        arr = np.array([mods[i] for i in ids])
        normals = np.array([K.plane_normal(c) for c in arr])
        seen = {}
        for name, fr in frames.items():
            v = K.view_rule(fr, arr, normals, 640, 512)
            seen[name] = {ids[i] for i in np.flatnonzero(v)}
        out[group] = dict(group=group, frames=frames, corners=mods, seen=seen, width=640, height=512)
    return out


def dump(obj, path):
    with open(path, "wb") as f:
        pickle.dump(obj, f)


def write_outlines(sc, mp, k, drop=()):
    """Stand-in for service B: the projected outline of every viewed panel except those in `drop`."""
    raw = sc["raws"][k]
    fr = mp[raw["group"]]["frames"][raw["frame"]]
    masks = []
    for s in np.flatnonzero(sc["vis"][k]):
        if int(s) in drop:
            continue
        pix, _, _ = K.project(fr, sc["corners"][raw["group"]][s])
        m = np.zeros((512, 640), np.uint8)
        cv2.fillConvexPoly(m, cv2.convexHull(np.round(pix).astype(np.int32)), 1)
        masks.append(m.astype(bool))
    stack = np.array(masks, bool) if masks else np.zeros((0, 512, 640), bool)
    out = K.sam_path(raw["group"], raw["frame"])
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, kept=np.packbits(stack, axis=-1), shape=np.array(stack.shape), total=len(masks))


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (K.STORE, M.WORK, K.WAY)
        K.STORE, M.WORK = Path(self.tmp.name) / "store", Path(self.tmp.name) / "work"

    def tearDown(self):
        K.STORE, M.WORK, K.WAY = self.saved
        self.tmp.cleanup()

    def test_projection_matches_opencv(self):
        fr = dict(R=look(np.array([1.0, -6, 10]), [2, 1, 1]), centre=np.array([1.0, -6, 10]), K=CAMERA,
                  dist=np.array([-0.06, 0.35, -0.018, 0.0006, -0.19]))
        pts = plant().reshape(-1, 3)
        mine, z, _ = K.project(fr, pts)
        rvec = cv2.Rodrigues(fr["R"])[0]
        ref = cv2.projectPoints(pts, rvec, -fr["R"] @ fr["centre"], CAMERA, fr["dist"])[0][:, 0, :]
        self.assertTrue((z > 0).all())
        self.assertLess(np.abs(mine - ref).max(), 1e-6)

    def test_view_rule(self):
        corners = plant()
        normals = np.array([K.plane_normal(c) for c in corners])
        self.assertTrue((normals[:, 1] < 0).all() and (normals[:, 2] > 0).all())
        front = dict(R=look(np.array([3.0, -6, 9]), [3, 0.7, 1.5]), centre=np.array([3.0, -6, 9]), K=CAMERA, dist=np.zeros(5))
        v = K.view_rule(front, corners, normals, 640, 512)
        self.assertTrue(v.any() and not v.all())
        behind = dict(R=look(np.array([3.0, 6, 2.0]), [3, 0.7, 1.5]), centre=np.array([3.0, 6, 2.0]), K=CAMERA,
                      dist=np.zeros(5))
        self.assertFalse(K.view_rule(behind, corners[:16], normals[:16], 640, 512).any())

    def test_join_recovers_the_shift(self):
        mp = maps()
        panels, shift, info = K.build_panels(mp)
        self.assertEqual(info["matched"], 32)
        self.assertLess(np.abs(shift - (-np.array([0.3, -0.2, 0.6]))).max(), 1e-9)
        self.assertTrue(all(p["a"][1:] == p["b"][1:] for p in panels))

    def test_load_map_reads_pv_hawk_files(self):
        root = M.WORK / "single_rows"
        (root / "mapping" / "cluster_000000").mkdir(parents=True)
        (root / "tracking").mkdir()
        lat, lon = K.LAT0 + 10 / K.EARTH, K.LON0
        dump((lat, lon, 2.0), root / "mapping" / "reference_lla.pkl")
        g = nx.Graph()
        R = look(np.array([0.0, -5, 10]), [0, 0, 0])
        g.add_node("frame_000003", pose=np.r_[Rotation.from_matrix(R.T).as_rotvec(), [0.0, -5, 10]],
                   camera_matrix=CAMERA, dist_coeffs=np.zeros((1, 5)))
        dump(g, root / "mapping" / "pose_graph.pkl")
        c = plant()[:3]
        dump({"corners": {"t1": c[0], "t3": c[2]}, "centers": {}}, root / "mapping" / "modules_refined.pkl")
        dump([["t1", "t2"]], root / "mapping" / "merged_modules.pkl")
        with open(root / "tracking" / "tracks.csv", "w", newline="") as f:
            csv.writer(f).writerows([["frame_000003", "mask_000000", "t2"], ["frame_000003", "mask_000001", "t9"],
                                     ["frame_000004", "mask_000000", "t3"]])
        (root / "mapping" / "cluster_000000" / "reconstruction.json").write_text(
            json.dumps([{"cameras": {"c": {"width": 640, "height": 512}}}]))
        mp = K.load_map("single_rows")
        self.assertEqual(mp["seen"], {"frame_000003": {"t1"}, "frame_000004": {"t3"}})
        np.testing.assert_allclose(mp["corners"]["t1"], c[0] + [0, 10, 2], atol=1e-6)
        np.testing.assert_allclose(mp["frames"]["frame_000003"]["centre"], [0, 5, 12], atol=1e-6)
        np.testing.assert_allclose(mp["frames"]["frame_000003"]["R"], R, atol=1e-9)

    def test_case_plan_and_view_check(self):
        mp = maps()
        panels, shift, _ = K.build_panels(mp)
        sc = K.build_case(mp, panels, shift)
        rows = K.view_check(mp, panels, sc)
        self.assertEqual([r["precision"] for r in rows], [1.0, 1.0, 1.0])
        live, lost = K.coverable(sc)
        self.assertEqual(lost, [])
        result, I = K.plan(sc)
        self.assertEqual(result["status"], "processing only")
        self.assertTrue(strict_ok(I, K.mask(result["added"])))
        stored, trips = K.frames_in(sc, result["added"])
        self.assertTrue(stored and not trips)
        ref = K.references(sc, I, result)
        self.assertEqual(ref["exact"]["mip_status"], "optimal")
        self.assertLessEqual(ref["exact"]["mip_cost"], result["extra_cost"])
        self.assertEqual(ref["every"]["cost"], ref["every"]["frames"] * 200)

    def test_replay_rounds(self):
        mp = maps()
        panels, shift, _ = K.build_panels(mp)
        sc = K.build_case(mp, panels, shift)
        first, _ = K.plan(sc)
        stored, _ = K.frames_in(sc, first["added"])
        # Everything recovered: one round confirms every panel.
        calls = []

        def all_views(items):
            calls.append(list(items))
            for group, frame in items:
                k = next(i for i, r in enumerate(sc["raws"]) if r["group"] == group and r["frame"] == frame)
                write_outlines(sc, mp, k)
        rounds, processed, views = K.replay(sc, mp, first, all_views)
        self.assertEqual(len(rounds), 1)
        self.assertEqual(rounds[0]["panels_confirmed"], sc["n"])
        self.assertEqual(rounds[0]["views_recovered"], rounds[0]["views_planned"])
        self.assertEqual(sorted(processed), stored)
        # Service B misses panel 0 in every first-round frame: a second round adds frames for it.
        K.WAY = "missing"
        drop_first = set(stored)

        def some_views(items):
            for group, frame in items:
                k = next(i for i, r in enumerate(sc["raws"]) if r["group"] == group and r["frame"] == frame)
                write_outlines(sc, mp, k, drop={0} if k in drop_first else ())
        rounds, processed, views = K.replay(sc, mp, first, some_views)
        self.assertGreaterEqual(len(rounds), 2)
        self.assertEqual(rounds[0]["panels_confirmed"], sc["n"] - 1)
        self.assertEqual(rounds[-1]["panels_confirmed"], sc["n"])
        self.assertTrue(set(stored) < set(processed))

    def test_service_b_keeps_module_shapes(self):
        K.WAY = "default"
        frame = M.WORK / "single_rows" / "splitted" / "radiometric" / "frame_000000.tiff"
        frame.parent.mkdir(parents=True)
        img = (np.arange(512 * 640).reshape(512, 640) % 4000 + 20000).astype(np.uint16)
        cv2.imwrite(str(frame), img)
        rgb = K.thermal_to_rgb(img)
        self.assertEqual((rgb.shape, rgb.dtype, rgb.min(), rgb.max()), ((512, 640, 3), np.uint8, 0, 255))

        class Fake:
            def generate(self, image):
                box, strip = np.zeros(image.shape[:2], bool), np.zeros(image.shape[:2], bool)
                box[100:140, 200:265] = True
                strip[300:310, 50:400] = True
                return [{"segmentation": box}, {"segmentation": strip}]
        self.assertEqual(K.run_service_b([("single_rows", "frame_000000")], Fake()), 1)
        self.assertEqual(K.run_service_b([("single_rows", "frame_000000")], Fake()), 0)
        kept, total = K.load_outlines("single_rows", "frame_000000")
        self.assertEqual((kept.shape, total, int(kept.sum())), ((1, 512, 640), 2, 40 * 65))


if __name__ == "__main__":
    unittest.main(verbosity=2)
