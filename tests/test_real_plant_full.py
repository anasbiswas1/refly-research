"""Offline checks of the notebook 19 engine on a small synthetic plant whose two maps disagree by more than one
module width: places, matching, its two checks and the stop rule, carrying camera positions between the maps, the
views rebuilt with OpenCV, the paper's two programs, the plans, fewer stored frames, the replay and the records."""
import sys
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
import cv2
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config as C
import real_plant_map as M
import real_plant_case as K
import real_plant_full as F
import sensitivity as S
from repair import mask

CAMERA = np.array([[768.0, 0, 320], [0, 769.0, 256], [0, 0, 1]])
TILT = math.radians(12)
LINES, PER_LINE = 4, 14
PITCH = 1.02


def truth():
    """Two rows, each two lines of fourteen modules (1.0 m along the line, 1.6 m up the slope), facing south. A wider
    gap follows every fifth module, as between mounting tables. Returns {(line, position): 4 x 3 corners}."""
    n = np.array([0, -math.sin(TILT), math.cos(TILT)])
    u = np.array([1.0, 0, 0])
    v = np.cross(n, u)
    out = {}
    for line in range(LINES):
        row, upper = divmod(line, 2)
        for k in range(PER_LINE):
            x = k * PITCH + 0.07 * (k // 5)
            c = np.array([x, row * 7.0 + upper * 1.6 * math.cos(TILT), 1.2 + upper * 1.6 * math.sin(TILT)])
            out[(line, k)] = np.array([c + a * 0.5 * u + b * 0.8 * v for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    return out


def drift():
    """How the map of camera A differs from the map of camera B: a little longer, turned, tilted and moved by more
    than one module width."""
    yaw, lean = math.radians(0.4), math.radians(2.0)
    rz = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, math.cos(lean), -math.sin(lean)], [0, math.sin(lean), math.cos(lean)]])
    A = rz @ rx @ np.diag([1.01, 1.0, 1.0])
    t = np.array([1.25, -0.45, -5.0])
    return A, t


def nadir(pos):
    """A camera looking straight down with the line of modules running up the image."""
    fwd = np.array([0.0, 0, -1])
    down = np.array([-1.0, 0, 0])
    return dict(R=np.vstack([np.cross(down, fwd), down, fwd]), centre=np.asarray(pos, float), K=CAMERA, dist=np.zeros(5))


def moved(frame, A, t):
    """The same camera in the drifted map: its position and its axes follow the map."""
    R = frame["R"] @ np.linalg.inv(A)
    R = np.vstack([K.unit(R[0]), K.unit(R[1] - (R[1] @ K.unit(R[0])) * K.unit(R[0])), np.zeros(3)])
    R[2] = np.cross(R[0], R[1])
    return dict(frame, R=R, centre=A @ frame["centre"] + t)


def shade(key):
    """The module's own brightness, the same in both scans."""
    return float(np.random.default_rng(1000 + 50 * key[0] + key[1]).normal(0, 120))


def maps(missing_b=((3, PER_LINE - 1),), stray=True):
    cells = truth()
    A, t = drift()
    length = (PER_LINE - 1) * PITCH + 0.2
    flights = {"single_rows": [], "double_rows": []}
    for row in range(2):
        for x in np.arange(-1.0, length + 1.0, 0.7):
            flights["single_rows"].append(nadir([x, row * 7.0 + 0.8, 12.0]))
    for x in np.arange(-1.0, length + 1.0, 0.9):
        flights["double_rows"].append(nadir([x, 4.3, 17.0]))
    out = {}
    for group, prefix in (("double_rows", "a"), ("single_rows", "b")):
        mods = {f"{prefix}{line}_{k:02d}": c for (line, k), c in cells.items()
                if not (group == "single_rows" and (line, k) in missing_b)}
        frames = {f"frame_{i:06d}": fr for i, fr in enumerate(flights[group])}
        if group == "double_rows":
            mods = {k: c @ A.T + t for k, c in mods.items()}
            frames = {k: moved(fr, A, t) for k, fr in frames.items()}
            if stray:
                mods["a_stray"] = cells[(1, PER_LINE - 1)] @ A.T + t + [6.0, 0.3, 0]
        ids = sorted(mods)
        arr = np.array([mods[i] for i in ids])
        normals = np.array([K.plane_normal(c) for c in arr])
        seen = {name: {ids[i] for i in np.flatnonzero(K.view_rule(fr, arr, normals, 640, 512))}
                for name, fr in frames.items()}
        out[group] = dict(group=group, frames=frames, corners=mods, seen=seen, width=640, height=512)
    return out


def key_of(name):
    line, k = name[1:].split("_")
    return int(line), int(k)


def write_frames(mp, noise=20.0):
    """Thermal frames of the synthetic plant: every module is drawn with its own brightness."""
    for group, m in mp.items():
        folder = M.WORK / group / "splitted" / "radiometric"
        folder.mkdir(parents=True, exist_ok=True)
        ids = sorted(k for k in m["corners"] if k != "a_stray")
        for i, (name, fr) in enumerate(sorted(m["frames"].items())):
            rng = np.random.default_rng(7 + i)
            img = rng.normal(24000 + 40 * math.sin(i), noise, (512, 640))
            for k in ids:
                pix, z, _ = K.project(fr, m["corners"][k])
                if (z > 0).all() and (np.abs(pix) < 4000).all():
                    layer = np.zeros((512, 640), np.uint8)
                    cv2.fillConvexPoly(layer, cv2.convexHull(np.round(pix).astype(np.int32)), 1)
                    img[layer.astype(bool)] = 25000 + 40 * math.sin(i) + shade(key_of(k)) + rng.normal(0, noise, int(layer.sum()))
            cv2.imwrite(str(folder / f"{name}.tiff"), np.clip(img, 0, 65535).astype(np.uint16))


def write_outlines(sc, mp, k, drop=()):
    """Stand-in for P1: the projected outline of every viewed panel except those in `drop`."""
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
    @classmethod
    def setUpClass(cls):
        cls.maps = maps()
        cls.panels, cls.info, cls.lines = F.match(cls.maps)
        cls.geo = F.geometry(cls.maps, cls.panels)
        cls.sc = F.economy(cls.geo)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (K.STORE, M.WORK, K.WAY, F.STORE, F.REPORTS, F.FIGURES, F.EVIDENCE, C.DESIGN_LOG)
        root = Path(self.tmp.name)
        K.STORE, M.WORK, F.STORE = root / "store18", root / "work", root / "store19"
        F.REPORTS, F.FIGURES = C.REPO_DIR / "reports" / "_test19", C.REPO_DIR / "figures" / "_test19"

    def tearDown(self):
        import shutil
        for folder in (F.REPORTS, F.FIGURES):
            shutil.rmtree(folder, ignore_errors=True)
        K.STORE, M.WORK, K.WAY, F.STORE, F.REPORTS, F.FIGURES, F.EVIDENCE, C.DESIGN_LOG = self.saved
        self.tmp.cleanup()

    def test_places(self):
        cells = truth()
        keys = sorted(cells)
        where, info = F.place(np.array([cells[k].mean(0) for k in keys]))
        self.assertEqual((info["lines"], info["full"], info["rows"]), (LINES, PER_LINE, [0, 0, 1, 1]))
        self.assertEqual([tuple(w) for w in where], keys)
        # A line that lacks its west end module is placed against the other line of its row.
        short = [k for k in keys if k != (2, 0)]
        where, info = F.place(np.array([cells[k].mean(0) for k in short]))
        self.assertEqual([tuple(w) for w in where], short)
        # A missing module inside a line leaves its position free.
        holed = [k for k in keys if k != (1, 6)]
        where, _ = F.place(np.array([cells[k].mean(0) for k in holed]))
        self.assertEqual([tuple(w) for w in where], holed)

    def test_match_joins_the_same_module(self):
        self.assertEqual(self.info["panels"], LINES * PER_LINE - 1)
        self.assertEqual((self.info["only_A"], self.info["only_B"], self.info["strays_A"]), (2, 0, 1))
        self.assertTrue(all(key_of(p["a"]) == key_of(p["b"]) == (p["line"], p["pos"]) for p in self.panels))
        # The rule of notebook 18 pairs most of these modules with their neighbour.
        old = F.previous_rule(self.maps, self.panels)
        self.assertGreater(old["neighbour"], old["same_module"])
        self.assertEqual(old["pairs"], old["same_module"] + old["neighbour"] + old["other"])

    def test_stop_when_the_maps_differ(self):
        mp = maps()
        mp["single_rows"]["corners"] = {k: v for k, v in mp["single_rows"]["corners"].items() if key_of(k)[0] != 0}
        with self.assertRaises(F.Stop):
            F.match(mp)

    def test_spacing_check(self):
        saved = F.MIN_POINTS
        F.MIN_POINTS = 8
        try:
            rows, summary = F.spacing_check(self.maps, self.panels, self.info)
        finally:
            F.MIN_POINTS = saved
        self.assertEqual(summary["lines"], 3)                 # the line with a missing module is not used
        self.assertEqual(summary["best_shift_0"], 3)
        self.assertEqual(F.shifted(np.arange(5), np.arange(5), 1)[0].tolist(), [0, 1, 2, 3])
        self.assertEqual(F.shifted(np.arange(5), np.arange(5), -2)[1].tolist(), [0, 1, 2])
        self.assertIsNone(F.correlate(np.arange(5.0), np.arange(5.0)))       # too few positions

    def test_thermal_check_and_gate(self):
        saved = (F.MIN_POINTS, F.WINDOW)
        F.MIN_POINTS, F.WINDOW = 8, 5
        try:
            write_frames(self.maps)
            values = F.thermal_values(self.maps, self.sc)
            rows, summary = F.thermal_check(values, self.panels, self.info)
            self.assertEqual((summary["best_shift"], summary["decisive"]), (0, True))
            self.assertTrue(F.gate(summary)["go"])
            # Panels paired with their neighbour: the images point to a shift of one position and the gate stops.
            b_at = {(p["line"], p["pos"]): p["b"] for p in self.panels}
            wrong = [dict(p, b=b_at[(p["line"], p["pos"] + 1)]) for p in self.panels if (p["line"], p["pos"] + 1) in b_at]
            geo = F.geometry(self.maps, wrong)
            rows, summary = F.thermal_check(F.thermal_values(self.maps, F.economy(geo)), wrong, self.info)
            self.assertEqual((abs(summary["best_shift"]), summary["decisive"]), (1, True))
            self.assertFalse(F.gate(summary)["go"])
            flat = dict(summary, decisive=False)
            self.assertTrue(F.gate(flat)["go"])
        finally:
            F.MIN_POINTS, F.WINDOW = saved

    def test_camera_positions_are_carried(self):
        A, t = drift()
        frames = self.maps["double_rows"]["frames"]
        names = sorted(frames)
        for k, raw in enumerate(self.sc["raws"][:self.sc["n_hist"]]):
            if raw["group"] != "double_rows" or not self.sc["vis"][k].any():
                continue
            real = np.linalg.inv(A) @ (frames[raw["frame"]]["centre"] - t)
            self.assertLess(np.linalg.norm(raw["pos"] - real), 0.35, raw["frame"])
        self.assertGreater(self.geo["record"]["carried_with_rotation"], 0)
        self.assertEqual(len(names), self.geo["record"]["frames_A"])
        pos, left, turn = F.carry([[0, 0, 0], [1, 0, 0], [2, 0, 0]], [[0, 1, 0], [1, 1, 0], [2, 1, 0]], [0, 0, 5])
        self.assertFalse(turn)                                # points on one line: a shift alone
        np.testing.assert_allclose(pos, [0, 1, 5])

    def test_views_rebuilt_with_opencv(self):
        self.assertEqual(self.geo["record"]["views_disagree"], 0)
        self.assertTrue((self.sc["vis"] == self.sc["check_vis"]).all())
        fr = dict(self.maps["single_rows"]["frames"]["frame_000004"], dist=np.array([-0.06, 0.35, -0.018, 0.0006, -0.19]))
        c = self.sc["corners"]["single_rows"]
        n = np.array([K.plane_normal(x) for x in c])
        np.testing.assert_array_equal(F.opencv_views(fr, c, n, 640, 512), K.view_rule(fr, c, n, 640, 512))

    def test_programs_match_the_paper(self):
        keep = F.kept_frames(self.sc["n_hist"], 0.15, 0)
        sc = F.economy(self.geo, keep)
        rows, empty = S.panels(sc, 0, F.LOSS, "a")
        self.assertFalse(empty)
        trips = {t["job"] for t in sc["trips"]}
        mine = F.program(S.projected(rows, trips), trips, {j: 1 for j in trips})
        theirs = S.optimize(S.projected(rows, trips), trips, {j: 1 for j in trips})
        self.assertEqual((mine["status"], mine["value"]), ("optimal", theirs["value"]))
        cost = [q["cost"] for q in sc["jobs"]]
        mine = F.program(rows, trips, cost, fixed=theirs["value"])
        self.assertEqual(mine["value"], S.optimize(rows, trips, cost, fixed=theirs["value"])["value"])

    def test_groups_and_price_search(self):
        rows = (((1, 2), (3,)), ((3, 4),), ((7, 8),), ((8, 9), (7, 10)))
        self.assertEqual([len(g) for g in F.groups_of(rows)], [2, 2])
        self.assertEqual(sorted(sum(F.groups_of(rows), ())), sorted(rows))
        fee = [100] * 12
        price, jobs = F.search_price(rows[:2], fee)
        self.assertEqual((price, jobs), (200, [3, 4]))
        price, jobs = F.search_price((((5, 6), (5, 7)),), fee, flown={5})
        self.assertEqual((price, len(jobs)), (200, 2))
        self.assertEqual(F.greedy_at((((5, 6),), ((8, 9),)), fee, {5, 8}, {5}), None)

    def test_plan_with_every_frame_kept(self):
        refly = F.plan(self.sc, "a", price_seconds=60)
        self.assertEqual((refly["status"], refly["flights"], refly["empty"]), ("optimal", 0, []))
        stored, trips = F.frames_of(self.sc, refly["jobs"])
        self.assertTrue(stored and not trips)
        self.assertEqual(refly["price"], len(stored) * F.FEE)
        fly = F.plan(self.sc, "c", price_seconds=60)
        self.assertEqual(fly["status"], "optimal")
        self.assertGreater(fly["flights"], 0)
        self.assertFalse(F.frames_of(self.sc, fly["jobs"])[0])
        gre = F.greedy(self.sc)
        self.assertEqual((gre["status"], gre["flights"]), ("found", 0))
        self.assertGreaterEqual(gre["price"], refly["price"])
        ref = F.reference_milp(self.sc, seconds=60)
        self.assertEqual(ref["mip_status"], "optimal")
        self.assertEqual((ref["mip_trips"], ref["mip_cost"] / C.COST_SCALE), (0, refly["price"]))
        # With no time for the price program the plan comes from the paper's price search and still passes the check.
        quick = F.plan(self.sc, "a", price_seconds=0.0)
        self.assertIn(quick["status"], ("optimal", "best found"))
        self.assertEqual(quick["flights"], 0)
        self.assertGreaterEqual(quick["price"], refly["price"])
        self.assertLessEqual(quick["bound"], refly["price"])
        only = F.plan(self.sc, "a", price=False)
        self.assertEqual((only["status"], only["flights"], only["jobs"]), ("count proved", 0, None))
        table = F.plan_table(self.sc, refly, fly, gre, ref)
        self.assertEqual([r["method"] for r in table],
                         ["REFLY", "Trip-aware greedy", "Reprocess every frame", "Flying again", "MILP"])
        self.assertGreaterEqual(table[2]["price"], refly["price"])

    def test_open_flight_count_is_reported_with_its_bounds(self):
        """When time runs out before a count is proved, the records give the lower bound and the best count found."""
        proved = F.plan(self.sc, "c", price_seconds=60)
        real = F.program

        def stopped(rows, trips, cost, fixed=None, seconds=0):
            r = real(rows, trips, cost, fixed=fixed, seconds=60)
            return dict(r, status="limit", bound=r["value"] - 1.4)

        F.program = stopped
        try:
            fly = F.plan(self.sc, "c")
            draw = F.one_draw(self.geo, 0.1, 0, None)
        finally:
            F.program = real
        self.assertEqual((fly["status"], fly["flights"], fly["jobs"]), ("count open", None, None))
        self.assertEqual((fly["flights_at_least"], fly["flights_found"]), (proved["flights"] - 1, proved["flights"]))
        self.assertEqual(F.flights_floor(fly), proved["flights"] - 1)
        self.assertEqual(F.flights_floor(proved), proved["flights"])
        self.assertEqual(F.flights_text(fly), f"at least {proved['flights'] - 1} flights")
        self.assertEqual((draw["refly_status"], draw["refly_flights"]), ("count open", None))
        self.assertIsNotNone(draw["refly_flights_at_least"])
        refly, gre = F.plan(self.sc, "a", price_seconds=60), F.greedy(self.sc)
        table = F.plan_table(self.sc, refly, fly, gre, F.reference_milp(self.sc, seconds=60))
        again = table[3]
        self.assertEqual((again["method"], again["new_flights"]), ("Flying again", None))
        self.assertEqual((again["flights_at_least"], again["flights_best_found"]),
                         (proved["flights"] - 1, proved["flights"]))
        self.assertIn("at least", F.row_flights(again))
        self.assertEqual((table[0]["flights_at_least"], table[0]["flights_best_found"]), (0, 0))
        rows = [draw, dict(draw, draw=1, refly_flights=2, greedy_flights=3)]
        shares = F.condition_table(rows, refly, fly, gre)
        self.assertEqual([r["flying_again_flights"] for r in shares], [None, None])
        self.assertEqual({r["flying_again_at_least"] for r in shares}, {proved["flights"] - 1})
        self.assertEqual(shares[0]["flights_saved_mean"], proved["flights"] - 1)      # measured from the lower bound
        self.assertEqual((shares[1]["refly_count_open"], shares[1]["refly_flights_mean"]), (1, 2.0))
        nothing = dict(fly, flights_at_least=None, flights_found=None)               # no bound and no plan at all
        self.assertEqual(F.flights_text(nothing), "flight count open")
        self.assertIsNone(F.condition_table(rows, refly, nothing, gre)[0]["flights_saved_mean"])
        import house_figures as H
        made = F.figure_steps(dict(frames_all=7836, frames_stored=3129, panels=2373, trips=672, flights=0,
                                   frames_plan=600, fly_flights=None, fly_at_least=1234, views_recovered=9000,
                                   views_planned=9050, confirmed=2370))
        self.assertEqual((H.OVERLAPS["real_plant_steps"], F.CLIPPED["real_plant_steps"]), ([], []))
        self.assertEqual(made["png"][:4], b"\x89PNG")

    def test_fewer_stored_frames_need_flights(self):
        fly = F.plan(self.sc, "c", price_seconds=60)
        rows = F.conditions(self.geo, fly["flights"], workers=1, seconds=30, shares=(0.75, 0.1), draws=2)
        self.assertEqual(len(rows), 4)
        thin = [r for r in rows if r["share_kept"] == 0.1]
        self.assertTrue(all(r["refly_flights"] is not None and r["refly_flights"] <= fly["flights"] for r in rows))
        self.assertTrue(any(r["refly_flights"] > 0 for r in thin))
        self.assertTrue(all(r["greedy_flights"] is None or r["greedy_flights"] >= r["refly_flights"] for r in rows))
        again = F.conditions(self.geo, fly["flights"], workers=2, seconds=30, shares=(0.75, 0.1), draws=2)
        self.assertEqual(again, rows)                          # finished draws are read back
        refly = F.plan(self.sc, "a", price_seconds=60)
        table = F.condition_table(rows, refly, fly, F.greedy(self.sc))
        self.assertEqual([r["share_kept"] for r in table], [1.0, 0.75, 0.1])
        self.assertEqual(table[0]["refly_flights_mean"], 0)

    def test_replay_rounds(self):
        first = F.plan(self.sc, "a", price_seconds=60)
        stored, _ = F.frames_of(self.sc, first["jobs"])

        def all_views(items):
            for group, frame in items:
                k = next(i for i, r in enumerate(self.sc["raws"]) if r["group"] == group and r["frame"] == frame)
                write_outlines(self.sc, self.maps, k)
        rounds, processed, views = F.replay(self.sc, self.maps, first, all_views, seconds=60)
        self.assertEqual(len(rounds), 1)
        self.assertEqual(rounds[0]["panels_confirmed"], self.sc["n"])
        self.assertEqual(sorted(processed), stored)
        # P1 misses one panel in every first-round frame: a second round adds frames for it.
        K.WAY = "missing"
        first_round = set(stored)
        lost = next(i for i, p in enumerate(self.panels) if (p["line"], p["pos"]) == (1, 7))

        def some_views(items):
            for group, frame in items:
                k = next(i for i, r in enumerate(self.sc["raws"]) if r["group"] == group and r["frame"] == frame)
                write_outlines(self.sc, self.maps, k, drop={lost} if k in first_round else ())
        rounds, processed, views = F.replay(self.sc, self.maps, first, some_views, seconds=60)
        self.assertGreaterEqual(len(rounds), 2)
        self.assertEqual(rounds[0]["panels_confirmed"], self.sc["n"] - 1)
        self.assertEqual((rounds[1]["trips_planned"], rounds[-1]["panels_confirmed"]), (0, self.sc["n"]))
        self.assertTrue(set(stored) < set(processed))
        self.assertTrue(self.sc["vis"][stored].sum() > 0)      # the case itself is left as it was

    def test_figures_and_records(self):
        import house_figures as H
        write_frames(self.maps)
        first = F.plan(self.sc, "a", price_seconds=60)
        stored, _ = F.frames_of(self.sc, first["jobs"])
        for k in stored:
            write_outlines(self.sc, self.maps, k, drop={3})
        views = {k: K.recovered(self.sc, self.maps, k) for k in stored}
        example = max(stored, key=lambda k: (int(self.sc["vis"][k].sum()), -k))
        made = dict(real_plant_full=F.figure_case(self.sc, self.maps, stored, views, example),
                    real_plant_steps=F.figure_steps(dict(frames_all=7836, frames_stored=3129, panels=2373, trips=384,
                                                         flights=0, frames_plan=600, fly_flights=384,
                                                         views_recovered=9000, views_planned=9050, confirmed=2370)))
        self.assertEqual({k: H.OVERLAPS[k] for k in made}, {k: [] for k in made})
        self.assertEqual({k: F.CLIPPED[k] for k in made}, {k: [] for k in made})   # no label leaves the figure
        self.assertTrue(all(lo >= H.MIN_PT for name, lo, hi in H.LABELS if name in made))
        self.assertTrue(all(v["png"][:8] == b"\x89PNG\r\n\x1a\n" and v["pdf"][:4] == b"%PDF" for v in made.values()))
        root = Path(self.tmp.name)
        F.EVIDENCE, C.DESIGN_LOG = root / "evidence.md", root / "log.md"
        F.EVIDENCE.write_text("# Evidence\n\nold text\n")
        C.DESIGN_LOG.write_text("# Log\n")
        index = F.publish({"plan.csv": [dict(method="REFLY", price=1.0)], "empty.csv": []}, ["# Summary"], made,
                          dict(panels=self.sc["n"]))
        self.assertTrue(F.verify())
        self.assertEqual(len(index), 2 + 4 + 1)
        for _ in range(2):
            F.update_index()
            F.log_decision(["one line"])
        self.assertEqual(F.EVIDENCE.read_text().count(F.INDEX_MARK), 1)
        self.assertTrue(F.EVIDENCE.read_text().startswith("# Evidence\n\nold text"))
        self.assertEqual(C.DESIGN_LOG.read_text().count("Notebook 19"), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
