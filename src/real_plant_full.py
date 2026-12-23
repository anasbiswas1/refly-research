"""Notebook 19 engine. The real plant as a whole.

Notebook 18 joined the two PV Hawk maps by nearest module centre after one shift. The maps disagree by about one
module width in most lines, so that rule paired most modules with their neighbour. Here a module's place is its line
and its position along the line, and a panel is the same place in both maps. The matching is checked against the
spacing of the modules and against the thermal images. The case then covers the whole plant: REFLY without a flight
limit (exact flight count, then price), flying again, greedy, the replay on service P1, and the same event with only
part of the stored frames kept.

Names follow the paper: cameras A and B are the two scans, P0 is the PV Hawk detector, P1 is Segment Anything.
"""
import csv
import json
import math
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
import config as C
import real_plant_env as E
import real_plant_map as M
import real_plant_case as K
from scene import unit, seed_of
from compile import LO, HI
from repair import RepairIndex, bits, mask, minimal_options, processing_search
from pilot_scene import verify_plan
from pilot_methods import greedy_start, binary, compile_remaining as greedy_rows
import sensitivity as S

STAGE = "19_real_plant_full"
REPORTS, FIGURES = C.REPORTS / STAGE, C.FIGURES / STAGE
STORE = C.DATA / STAGE
PROTOCOL = C.DOCS / "real_plant_19.md"
EVIDENCE = C.DOCS / "manuscript_evidence.md"

FLIGHTS = K.FLIGHTS                      # PV Hawk group, scan letter, REFLY camera
CAMERA_OF = {g: s for g, s, _ in FLIGHTS}
SURVEY = K.SURVEY                        # the map that holds the panels (camera B)
LOSS = K.LOSS                            # service P0, the PV Hawk detector
P0, P1 = K.SVC_A, K.SVC_B
FEE = K.FEE_B                            # P1 fee per frame: the middle processing fee of the paper
TRIPS, BAND, COST = C.CFG["trips"], C.CFG["band_trips"], C.CFG["cost"]
BLOCK_M = 6.6                            # the paper's 8.8 m block scaled by 45/60, the two cameras' fields of view
SIDE_M, REACH, LEAST = 0.6, 5.5, 10      # chaining modules into lines
ROW_GAP_M = 3.0                          # lines closer than this form a row
SHIFTS = (-2, -1, 0, 1, 2)
WINDOW = 9                               # running median over positions, thermal check
SHRINK = 0.6                             # outline shrunk to this size before reading the thermal value
DECISIVE, MARGIN = 0.2, 0.05             # thermal check: mean correlation at the best shift, and its lead
MIN_POINTS = 20                          # positions needed on a line to correlate
SHARES = (0.75, 0.25)                    # stored frames kept, the two levels of the paper's design
DRAWS = 10
PRICE_SECONDS = 300                     # the price program, all groups together
COUNT_SECONDS = 120                     # the count program
DRAW_SECONDS = 30
MILP_SECONDS = 120
ROUNDS = K.ROUNDS
SEED = "refly-real-plant-19"


class Stop(Exception):
    """A stop rule of the protocol."""


# ----------------------------------------------------------------------------- lines and positions
def line_axis(centres):
    """Unit direction along the lines of modules (pointing east) and the spacing between neighbours."""
    c = np.asarray(centres, float)[:, :2]
    d = np.linalg.norm(c[:, None] - c[None], axis=2)
    np.fill_diagonal(d, np.inf)
    j = d.argmin(1)
    v = c[j] - c
    w, vec = np.linalg.eigh(v.T @ v)
    along = vec[:, -1]
    if along[0] < 0 or (abs(along[0]) < 1e-9 and along[1] < 0):
        along = -along
    return along, float(np.median(d[np.arange(len(c)), j]))


def find_lines(centres, along, pitch):
    """Lines of modules: each module is chained to the next one along the line. Returns the lines (index arrays from
    west to east, ordered from south to north) and the modules of chains shorter than LEAST."""
    c = np.asarray(centres, float)[:, :2]
    across = np.array([-along[1], along[0]])
    u, w = c @ along, c @ across
    order = np.argsort(u, kind="stable")
    us, ws = u[order], w[order]
    nxt = -np.ones(len(c), int)
    prv = -np.ones(len(c), int)
    for a, i in enumerate(order):
        b = a + 1
        while b < len(order) and us[b] - us[a] <= REACH * pitch:
            if us[b] - us[a] > 0.5 * pitch and abs(ws[b] - ws[a]) < SIDE_M:
                nxt[i] = order[b]
                break
            b += 1
    for i, j in enumerate(nxt):
        if j >= 0 and (prv[j] < 0 or u[i] > u[prv[j]]):
            prv[j] = i
    lines, strays = [], []
    for i in range(len(c)):
        if prv[i] >= 0 and nxt[prv[i]] == i:
            continue                                   # not the west end of a chain
        chain = [i]
        while nxt[chain[-1]] >= 0 and prv[nxt[chain[-1]]] == chain[-1]:
            chain.append(int(nxt[chain[-1]]))
        if len(chain) >= LEAST:
            lines.append(np.array(chain))
        else:
            strays.extend(chain)
    lines.sort(key=lambda idx: float(np.median(w[idx])))
    return lines, sorted(strays)


def positions(centres, line, along):
    """Position of each module of a line counted from its west end, leaving room for missing modules."""
    u = np.asarray(centres, float)[line, :2] @ along
    step = np.diff(u)
    gap = float(np.median(step))
    return np.r_[0, np.cumsum(np.maximum(np.rint(step / gap).astype(int), 1))]


def place(centres):
    """(line, position) of every module, -1 where it has none, with a record of the lines.

    A line whose span is shorter than the usual one lacks an end module; it is placed against the other line of its
    row. If that line is short too, both are left out."""
    c = np.asarray(centres, float)
    along, pitch = line_axis(c)
    across = np.array([-along[1], along[0]])
    lines, strays = find_lines(c, along, pitch)
    if not lines:
        raise Stop("no line of modules was found")
    pos = [positions(c, l, along) for l in lines]
    span = [int(p[-1]) + 1 for p in pos]
    full = int(np.bincount(span).argmax())
    side = [float(np.median(c[l, :2] @ across)) for l in lines]
    rows, k = [0], 0
    for a, b in zip(side[:-1], side[1:]):
        if b - a > ROW_GAP_M:
            k += 1
        rows.append(k)
    out = -np.ones((len(c), 2), int)
    left_out = []
    for i, l in enumerate(lines):
        off = 0
        if span[i] != full:
            mates = [m for m in range(len(lines)) if rows[m] == rows[i] and m != i and span[m] == full]
            west = lambda m: float((c[lines[m], :2] @ along).min())
            off = int(round((west(i) - west(mates[0])) / pitch)) if mates else -1
            if off < 0 or off + span[i] > full:
                left_out.append(i)
                continue
        out[l, 0] = i
        out[l, 1] = pos[i] + off
    info = dict(lines=len(lines), rows=rows, full=full, span=span, modules=[int(len(l)) for l in lines],
                strays=len(strays), left_out=left_out, pitch=round(pitch, 4),
                along=[round(float(x), 5) for x in along])
    return out, info


def places(mp):
    ids = sorted(mp["corners"])
    centres = np.array([mp["corners"][k].mean(0) for k in ids])
    where, info = place(centres)
    return ids, centres, where, info


def match(maps):
    """Panels: the same line and position in both maps. Returns the panels (ordered by line and position) and a
    record. Raises Stop when the two maps do not have the same lines and rows."""
    A, B = maps["double_rows"], maps["single_rows"]
    ia, ca, wa, fa = places(A)
    ib, cb, wb, fb = places(B)
    if fa["lines"] != fb["lines"] or fa["rows"] != fb["rows"] or fa["full"] != fb["full"]:
        raise Stop(f"the two maps do not have the same lines: camera A {fa['lines']} lines of {fa['full']}, "
                   f"camera B {fb['lines']} lines of {fb['full']}")
    at = {tuple(p): k for k, p in enumerate(wb) if p[0] >= 0}
    panels = []
    for k, p in enumerate(wa):
        if p[0] >= 0 and tuple(p) in at:
            panels.append(dict(a=ia[k], b=ib[at[tuple(p)]], line=int(p[0]), pos=int(p[1]), row=fa["rows"][int(p[0])]))
    panels.sort(key=lambda q: (q["line"], q["pos"]))
    rows = []
    for line in range(fa["lines"]):
        rows.append(dict(line=line, row=fa["rows"][line], modules_A=fa["modules"][line], modules_B=fb["modules"][line],
                         span_A=fa["span"][line], span_B=fb["span"][line],
                         panels=sum(1 for q in panels if q["line"] == line)))
    info = dict(modules_A=len(ia), modules_B=len(ib), lines=fa["lines"], rows=max(fa["rows"]) + 1, per_line=fa["full"],
                strays_A=fa["strays"], strays_B=fb["strays"], lines_left_out_A=fa["left_out"],
                lines_left_out_B=fb["left_out"], panels=len(panels), only_A=len(ia) - len(panels),
                only_B=len(ib) - len(panels), spacing_A_m=fa["pitch"], spacing_B_m=fb["pitch"])
    return panels, info, rows


def previous_rule(maps, panels):
    """The pairs of notebook 18 (nearest centre within 0.5 m after one shift), counted against the places."""
    old, shift, _ = K.build_panels(maps)
    where_a = {p["a"]: (p["line"], p["pos"]) for p in panels}
    where_b = {p["b"]: (p["line"], p["pos"]) for p in panels}
    same = beside = other = 0
    for q in old:
        a, b = where_a.get(q["a"]), where_b.get(q["b"])
        if a is None or b is None or a[0] != b[0]:
            other += 1
        elif a[1] == b[1]:
            same += 1
        elif abs(a[1] - b[1]) == 1:
            beside += 1
        else:
            other += 1
    return dict(pairs=len(old), same_module=same, neighbour=beside, other=other,
                shift_east_m=round(float(shift[0]), 3), shift_north_m=round(float(shift[1]), 3))


# ----------------------------------------------------------------------------- checks of the matching
def shifted(a, b, shift):
    """Entries of a and b that meet when b is moved by `shift` positions: a[i] with b[i + shift]."""
    if shift >= 0:
        return a[:len(a) - shift], b[shift:]
    return a[-shift:], b[:len(b) + shift]


def correlate(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < MIN_POINTS or np.std(a[ok]) == 0 or np.std(b[ok]) == 0:
        return None
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


def spacing_check(maps, panels, info):
    """Gaps between neighbouring modules along each complete line, correlated between the maps at each shift."""
    full = info["per_line"]
    rows = []
    for line in range(info["lines"]):
        ps = [p for p in panels if p["line"] == line]
        if len(ps) != full:
            continue
        seq = {}
        for key, group in (("a", "double_rows"), ("b", "single_rows")):
            c = np.array([maps[group]["corners"][p[key]].mean(0)[:2] for p in ps])
            gaps = np.linalg.norm(np.diff(c, axis=0), axis=1)
            seq[key] = gaps / np.median(gaps)
        r = {s: correlate(*shifted(seq["a"], seq["b"], s)) for s in SHIFTS}
        best = max((s for s in SHIFTS if r[s] is not None), key=lambda s: r[s], default=None)
        rows.append(dict(line=line, **{f"shift_{s:+d}": None if r[s] is None else round(r[s], 3) for s in SHIFTS},
                         best_shift=best))
    used = [r for r in rows if r["best_shift"] is not None]
    summary = dict(lines=len(used), best_shift_0=sum(r["best_shift"] == 0 for r in used),
                   mean={f"{s:+d}": round(float(np.mean([r[f"shift_{s:+d}"] for r in used])), 3) if used else None
                         for s in SHIFTS})
    return rows, summary


def shrunk(pix):
    centre = pix.mean(0)
    return centre + SHRINK * (pix - centre)


def thermal_values(maps, sc, read=None):
    """Brightness of every panel for each camera: the median raw thermal value inside the projected outline, minus
    the frame's median over its viewed panels, then the median over the camera's frames that view the panel."""
    import cv2
    read = read or (lambda group, frame: cv2.imread(str(K.frame_path(group, frame)), cv2.IMREAD_ANYDEPTH))
    out = {}
    for group, _, _ in FLIGHTS:
        mp = maps[group]
        seen = defaultdict(list)
        for k in range(sc["n_hist"]):
            raw = sc["raws"][k]
            if raw["group"] != group:
                continue
            panels = np.flatnonzero(sc["vis"][k])
            if len(panels) < 3:
                continue
            img = read(group, raw["frame"])
            assert img is not None, f"cannot read {K.frame_path(group, raw['frame'])}"
            fr = mp["frames"][raw["frame"]]
            vals = []
            for s in panels:
                pix, _, _ = K.project(fr, sc["corners"][group][s])
                quad = np.round(shrunk(pix)).astype(np.int32)
                x0, y0 = np.maximum(quad.min(0), 0)
                x1, y1 = np.minimum(quad.max(0) + 1, [img.shape[1], img.shape[0]])
                if x1 - x0 < 3 or y1 - y0 < 3:
                    vals.append(np.nan)
                    continue
                m = np.zeros((y1 - y0, x1 - x0), np.uint8)
                cv2.fillConvexPoly(m, cv2.convexHull(quad - [x0, y0]), 1)
                inside = img[y0:y1, x0:x1][m.astype(bool)]
                vals.append(float(np.median(inside)) if inside.size >= 9 else np.nan)
            vals = np.array(vals)
            if np.isfinite(vals).sum() < 3:
                continue
            vals = vals - np.nanmedian(vals)
            for s, v in zip(panels, vals):
                if np.isfinite(v):
                    seen[int(s)].append(v)
        out[group] = np.array([np.median(seen[s]) if seen[s] else np.nan for s in range(sc["n"])])
    return out


def detrend(x):
    """x minus its running median over WINDOW positions (missing values ignored)."""
    half = WINDOW // 2
    out = np.full(len(x), np.nan)
    for i in range(len(x)):
        part = x[max(0, i - half):i + half + 1]
        part = part[np.isfinite(part)]
        if np.isfinite(x[i]) and len(part) >= 3:
            out[i] = x[i] - np.median(part)
    return out


def thermal_check(values, panels, info):
    """The two cameras' panel brightness along each line, correlated at each shift."""
    full = info["per_line"]
    rows = []
    for line in range(info["lines"]):
        seq = {g: np.full(full, np.nan) for g in values}
        for s, p in enumerate(panels):
            if p["line"] == line:
                for g in values:
                    seq[g][p["pos"]] = values[g][s]
        a, b = detrend(seq["double_rows"]), detrend(seq["single_rows"])
        r = {s: correlate(*shifted(a, b, s)) for s in SHIFTS}
        best = max((s for s in SHIFTS if r[s] is not None), key=lambda s: r[s], default=None)
        rows.append(dict(line=line, **{f"shift_{s:+d}": None if r[s] is None else round(r[s], 3) for s in SHIFTS},
                         best_shift=best))
    used = [r for r in rows if r["best_shift"] is not None]
    mean = {s: float(np.mean([r[f"shift_{s:+d}"] for r in used])) if used else float("nan") for s in SHIFTS}
    order = sorted(SHIFTS, key=lambda s: -mean[s]) if used else []
    decisive = bool(used) and mean[order[0]] >= DECISIVE and mean[order[0]] - mean[order[1]] >= MARGIN
    summary = dict(lines=len(used), best_shift_0=sum(r["best_shift"] == 0 for r in used),
                   mean={f"{s:+d}": round(mean[s], 3) if used else None for s in SHIFTS},
                   best_shift=order[0] if used else None, decisive=decisive)
    return rows, summary


def gate(thermal):
    """The stop rule of the protocol."""
    if thermal["decisive"] and thermal["best_shift"] != 0:
        return dict(go=False, reason=f"the thermal images point to a shift of {thermal['best_shift']:+d} positions, "
                                     "not to the matching by line and position")
    if thermal["decisive"]:
        return dict(go=True, reason="the thermal images agree with the matching by line and position")
    return dict(go=True, reason="the thermal images could not decide; the matching stands on line and position")


# ----------------------------------------------------------------------------- positions of the camera A frames
def carry(points_a, points_b, pos):
    """pos carried from map A to map B by the rotation and shift that best overlay points_a on points_b. A shift alone
    when there are fewer than three points or they lie on one straight line. Returns the new position, the root mean
    square distance left, and whether a rotation was used."""
    pa, pb = np.asarray(points_a, float), np.asarray(points_b, float)
    ma, mb = pa.mean(0), pb.mean(0)
    qa, qb = pa - ma, pb - mb
    turn = False
    R = np.eye(3)
    if len(pa) >= 3:
        spread = np.linalg.svd(qa, compute_uv=False)
        if spread[1] / math.sqrt(len(pa)) >= 0.3:
            U, _, Vt = np.linalg.svd(qa.T @ qb)
            d = np.sign(np.linalg.det(Vt.T @ U.T))
            R = Vt.T @ np.diag([1.0, 1.0, d]) @ U.T
            turn = True
    left = float(np.sqrt(((qa @ R.T - qb) ** 2).sum(1).mean()))
    return R @ (np.asarray(pos, float) - ma) + mb, left, turn


# ----------------------------------------------------------------------------- the REFLY case
def trip_catalogue(corners, centres, normals, panels):
    """The paper's trip catalogue over the real rows. A row is cut into blocks BLOCK_M long. Per camera there is one
    trip with TRIPS['shots'] shots over every block, and one trip over every two and every four neighbouring blocks
    with BAND['shots_per_block'] shots per block. Shots stand off on the side the modules face and aim at their
    block."""
    facing = unit(normals.mean(0))
    across = unit(np.array([facing[0], facing[1], 0.0]))
    along = np.array([-across[1], across[0], 0.0])
    if along[0] < 0:
        along = -along
    row = np.array([p["row"] for p in panels])
    u = centres @ along
    blocks = {}
    for p in range(len(centres)):
        start = u[row == row[p]].min()
        blocks.setdefault((int(row[p]), int(math.floor((u[p] - start) / BLOCK_M))), []).append(p)
    middle = {key: centres[members].mean(0) for key, members in blocks.items()}
    top = corners[..., 2].max()
    front = (centres @ across).max()
    home = along * float((u.min() + u.max()) / 2) + across * (front + 5.0)
    home[2] = top + 5.0
    trips = []

    def add(kind, keys, cam, lateral, per_block, *seed):
        rng = np.random.default_rng(seed_of(SEED, "trip", kind, *seed, cam))
        back, alt = rng.uniform(*TRIPS["back"]), rng.uniform(*TRIPS["alt"])
        shots = []
        for key in keys:
            for lat in np.linspace(-lateral, lateral, per_block):
                p = middle[key] + along * lat + across * back
                p[:2] += rng.uniform(-TRIPS["jitter"], TRIPS["jitter"], 2)
                p[2] = middle[key][2] + alt
                shots.append((p, middle[key]))
        route = [home] + [s for s, _ in shots] + [home]
        length = float(sum(np.linalg.norm(b - a) for a, b in zip(route[:-1], route[1:])))
        cost = K.DISPATCH + COST["per_m"] * length + COST["per_shot"] * len(shots)
        trips.append(dict(kind=kind, blocks=[list(k) for k in keys], cam=cam, shots=shots, cost=cost,
                          members=sorted(m for k in keys for m in blocks[k])))

    for key in sorted(blocks):
        for cam in (0, 1):
            add("block", [key], cam, TRIPS["lateral"], TRIPS["shots"], key[0], key[1])
    for r in sorted({key[0] for key in blocks}):
        cols = sorted(key[1] for key in blocks if key[0] == r)
        for size in BAND["lengths"]:
            for start in range(0, len(cols), size):
                run = cols[start:start + size]
                if len(run) < 2:
                    continue
                for cam in (0, 1):
                    add(f"band{size}", [(r, c) for c in run], cam, BAND["lateral"], BAND["shots_per_block"], r, start)
    return trips, home


def opencv_views(frame, corners, normals, width, height):
    """The view rule rebuilt with OpenCV's projection instead of the engine's own."""
    import cv2
    n = corners.shape[0]
    pts = corners.reshape(-1, 3).astype(np.float64)
    rvec = cv2.Rodrigues(np.asarray(frame["R"], np.float64))[0]
    tvec = -np.asarray(frame["R"], np.float64) @ np.asarray(frame["centre"], np.float64)
    cam = np.asarray(frame["K"], np.float64)
    pix = cv2.projectPoints(pts, rvec, tvec, cam, np.asarray(frame["dist"], np.float64))[0].reshape(n, 4, 2)
    pin = cv2.projectPoints(pts, rvec, tvec, cam, np.zeros(5))[0].reshape(n, 4, 2)
    z = (pts @ np.asarray(frame["R"], np.float64)[2] + tvec[2]).reshape(n, 4)
    inside = ((z > 0).all(1) & (pix[..., 0] >= 0).all(1) & (pix[..., 0] <= width - 1).all(1)
              & (pix[..., 1] >= 0).all(1) & (pix[..., 1] <= height - 1).all(1)
              & (np.abs(pin[..., 0] - width / 2) <= width).all(1) & (np.abs(pin[..., 1] - height / 2) <= height).all(1))
    to_cam = np.asarray(frame["centre"], float) - corners.mean(1)
    cos = (to_cam * normals).sum(1) / np.linalg.norm(to_cam, axis=1)
    return inside & (cos >= K.COS_INC)


def geometry(maps, panels):
    """Everything about the case that does not depend on which stored frames are kept: panels, stored frames and
    their views, camera A positions carried into the map of camera B, the trip catalogue and its views."""
    A, B = maps["double_rows"], maps["single_rows"]
    corners = {"double_rows": np.array([A["corners"][p["a"]] for p in panels]),
               "single_rows": np.array([B["corners"][p["b"]] for p in panels])}
    centre_of = {g: c.mean(1) for g, c in corners.items()}
    normals_of = {g: np.array([K.plane_normal(c) for c in cs]) for g, cs in corners.items()}
    centres, normals = centre_of[SURVEY], normals_of[SURVEY]
    raws, vis, check, pos, left, turned = [], [], [], [], [], 0
    for group, _, cam in FLIGHTS:
        mp = maps[group]
        for name in sorted(mp["frames"]):
            fr = mp["frames"][name]
            v = K.view_rule(fr, corners[group], normals_of[group], mp["width"], mp["height"])
            w = opencv_views(fr, corners[group], normals_of[group], mp["width"], mp["height"])
            where = np.asarray(fr["centre"], float)
            if group != SURVEY:
                seen = np.flatnonzero(v)
                if not len(seen):                          # no view: carried with the nearest panel
                    seen = np.array([int(np.linalg.norm(centre_of[group][:, :2] - where[:2], axis=1).argmin())])
                where, rest, turn = carry(centre_of[group][seen], centres[seen], where)
                if v.any():
                    left.append(rest)
                    turned += int(turn)
            raws.append(dict(cam=cam, pos=where, fwd=fr["R"][2], kind="hist", trip=-1, svc0=P0, retained=True,
                             group=group, frame=name))
            vis.append(v)
            check.append(w)
            pos.append(where)
    n_hist = len(raws)
    trips, home = trip_catalogue(corners[SURVEY], centres, normals, panels)
    template = next(iter(B["frames"].values()))
    for t, tr in enumerate(trips):
        for p, target in tr["shots"]:
            fr = K.virtual_frame(p, target, template)
            raws.append(dict(cam=tr["cam"], pos=fr["centre"], fwd=fr["R"][2], kind="new", trip=t, svc0=-1,
                             retained=False, group="new", frame=f"trip{t:03d}"))
            vis.append(K.view_rule(fr, corners[SURVEY], normals, B["width"], B["height"]))
            check.append(opencv_views(fr, corners[SURVEY], normals, B["width"], B["height"]))
            pos.append(fr["centre"])
    vis, check = np.array(vis, bool), np.array(check, bool)
    left = np.array(left) if left else np.zeros(1)
    record = dict(frames_A=sum(r["group"] == "double_rows" for r in raws[:n_hist]),
                  frames_B=sum(r["group"] == "single_rows" for r in raws[:n_hist]),
                  carried_with_rotation=turned, fit_left_median_m=round(float(np.median(left)), 3),
                  fit_left_p90_m=round(float(np.percentile(left, 90)), 3),
                  views_engine=int(vis[:n_hist].sum()), views_opencv=int(check[:n_hist].sum()),
                  views_disagree=int((vis != check).sum()), trips=len(trips),
                  blocks=sum(t["kind"] == "block" for t in trips) // 2,
                  trips_over_two_blocks=sum(t["kind"] == "band2" for t in trips),
                  trips_over_four_blocks=sum(t["kind"] == "band4" for t in trips))
    return dict(n=len(panels), panels=panels, corners=corners, centre=centres, normal=normals, raws=raws,
                pos=np.array(pos), vis=vis & check, check_vis=check, n_hist=n_hist, trips=trips, home=home,
                record=record)


def economy(geo, kept=None):
    """The REFLY scene for one set of kept stored frames (all of them when kept is None): P0 products, P1 jobs for the
    kept frames, trips and the jobs on their frames."""
    n_hist = geo["n_hist"]
    keep = np.ones(n_hist, bool) if kept is None else np.asarray(kept, bool)
    scale = C.COST_SCALE
    raws = [dict(r, retained=bool(keep[k])) if k < n_hist else r for k, r in enumerate(geo["raws"])]
    trips = [dict(t) for t in geo["trips"]]
    jobs, products = [], []
    for k in range(n_hist):
        if keep[k]:
            products.append([(P0, ()), (P1, (len(jobs),))])
            jobs.append(dict(kind="proc", cost=int(round(scale * FEE)), raw=k, svc=P1, parent=-1, trip=-1))
        else:
            products.append([(P0, ())])
    r = n_hist
    for t, tr in enumerate(trips):
        tr["job"] = len(jobs)
        jobs.append(dict(kind="trip", cost=int(round(scale * tr["cost"])), raw=-1, svc=-1, parent=-1, trip=t))
        for _ in tr["shots"]:
            prods = []
            for s in (P0, P1):
                prods.append((s, (tr["job"], len(jobs))))
                jobs.append(dict(kind="proc", cost=int(round(scale * FEE)), raw=r, svc=s, parent=tr["job"], trip=-1))
            products.append(prods)
            r += 1
    assert r == len(raws)
    return dict(n=geo["n"], centre=geo["centre"], normal=geo["normal"], raws=raws, pos=geo["pos"], trips=trips,
                jobs=jobs, products=products, vis=geo["vis"], check_vis=geo["check_vis"], n_hist=n_hist,
                fee_of={P0: FEE, P1: FEE}, variation=False, corners=geo["corners"], home=geo["home"],
                panels=geo["panels"], kept=keep)


def drop_panels(sc, keep_panels):
    """The same case restricted to some panels."""
    keep_panels = list(keep_panels)
    return dict(sc, n=len(keep_panels), centre=sc["centre"][keep_panels], normal=sc["normal"][keep_panels],
                vis=sc["vis"][:, keep_panels], check_vis=sc["check_vis"][:, keep_panels],
                corners={g: c[keep_panels] for g, c in sc["corners"].items()},
                panels=[sc["panels"][i] for i in keep_panels])


def coverable(sc, paid=0, policy="a"):
    """Panels that keep at least one valid pair after P0 is revoked, and those that keep none."""
    _, empty = S.panels(sc, paid, LOSS, policy)
    bad = set(empty)
    return [s for s in range(sc["n"]) if s not in bad], sorted(bad)


def keep_panels(geo, keep):
    """The geometry restricted to some panels (trip members are not used after the catalogue is built)."""
    keep = list(keep)
    return dict(geo, n=len(keep), panels=[geo["panels"][i] for i in keep], centre=geo["centre"][keep],
                normal=geo["normal"][keep], vis=geo["vis"][:, keep], check_vis=geo["check_vis"][:, keep],
                corners={g: c[keep] for g, c in geo["corners"].items()})


def fingerprint(sc):
    """What a saved plan depends on: the engine, the panels, the kept frames and the jobs."""
    body = json.dumps([E.sha(C.SRC / "real_plant_full.py"), [(p["a"], p["b"]) for p in sc["panels"]],
                       np.flatnonzero(sc["kept"]).tolist(), len(sc["jobs"]), int(sc["vis"].sum())])
    import hashlib
    return hashlib.sha256(body.encode()).hexdigest()


def cached(name, sc, make):
    """A result saved on Drive, so that a session that stops does not plan again. It is reused only for the same
    engine and the same case."""
    path = STORE / "plans" / f"{name}.json"
    key = fingerprint(sc)
    if path.exists():
        saved = json.loads(path.read_text())
        if saved.get("key") == key:
            return saved["value"]
    value = make()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(dict(key=key, value=value), default=float))
    tmp.replace(path)
    return json.loads(path.read_text())["value"]


# ----------------------------------------------------------------------------- the paper's two programs
def program(rows, trips, cost, fixed=None, seconds=C.EXTENDED_SECONDS):
    """The paper's integer program (sensitivity.optimize): each job has a 0/1 switch, each panel spreads one unit of
    weight over its options, and the weight on options that use a job cannot exceed the job's switch. Unlike
    sensitivity.optimize this version also returns the best plan found and the solver's bound when time runs out."""
    if not rows:
        assert fixed in (None, 0)
        return dict(status="optimal", value=0, jobs=[], bound=0.0, seconds=0.0)
    started = time.perf_counter()
    ids = sorted({j for row in rows for b in row for j in b})
    index = {j: i for i, j in enumerate(ids)}
    objective = [int(cost[j]) for j in ids]
    count = len(ids)
    ii, jj, vv, lo, hi = [], [], [], [], []

    def constraint(cols, coeffs, lb, ub):
        i = len(lo)
        ii.extend([i] * len(cols))
        jj.extend(cols)
        vv.extend(coeffs)
        lo.append(lb)
        hi.append(ub)

    if fixed is not None:
        cols = [index[j] for j in ids if j in trips]
        constraint(cols, [1] * len(cols), fixed, fixed)
    for alternatives in rows:
        witnesses = defaultdict(list)
        slots = []
        for bundle in alternatives:
            pos = len(objective)
            objective.append(0)
            slots.append(pos)
            for j in bundle:
                witnesses[j].append(pos)
        constraint(slots, [1] * len(slots), 1, 1)
        for j, cols in witnesses.items():
            constraint(cols + [index[j]], [1] * len(cols) + [-1], -np.inf, 0)
    A = coo_matrix((vv, (ii, jj)), shape=(len(lo), len(objective))).tocsr()
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Unrecognized options detected.*")
        sol = milp(objective, integrality=[1] * count + [0] * (len(objective) - count),
                   constraints=LinearConstraint(A, lo, hi), bounds=Bounds(0, 1),
                   options={"mip_rel_gap": 0.0, "time_limit": seconds, "threads": 1})
    bound = getattr(sol, "mip_dual_bound", None)
    bound = float(bound) if bound is not None and np.isfinite(bound) else None
    out = dict(status={0: "optimal", 1: "limit", 2: "infeasible"}.get(sol.status, "unresolved"), value=None, jobs=None,
               bound=bound, seconds=round(time.perf_counter() - started, 3), options=len(objective) - count,
               switches=count)
    if sol.x is None:
        return out
    jobs = [j for j in ids if sol.x[index[j]] > 0.5]
    used = set(jobs)
    whole = float(np.max(np.abs(sol.x[:count] - np.rint(sol.x[:count])))) <= C.P3_TOL
    complete = all(any(used.issuperset(b) for b in row) for row in rows)
    right_count = fixed is None or len(used.intersection(trips)) == fixed
    if not (whole and complete and right_count):
        assert out["status"] != "optimal", "the solver reported an optimum that is not a plan"
        return out
    value = sum(int(cost[j]) for j in jobs)
    if out["status"] == "optimal":
        assert abs(value - sol.fun) < 1e-4 and abs(value - sol.mip_dual_bound) < 1e-4 and sol.mip_gap <= 1e-9
    return dict(out, value=value, jobs=jobs)


def groups_of(rows):
    """Panels split into groups that share no job; each group can be priced on its own."""
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for row in rows:
        first = find(row[0][0])
        for b in row:
            for j in b:
                other = find(j)
                if other != first:
                    parent[other] = first
    groups = defaultdict(list)
    for row in rows:
        groups[find(row[0][0])].append(row)
    return [tuple(g) for g in sorted(groups.values(), key=lambda g: (len(g), g))]


def search_price(rows, fee, flown=()):
    """The paper's price search (greedy start, then branch and bound under its node cap) on one group of panels, with
    the trips in `flown` already chosen. Returns (price, jobs) or None."""
    flown = set(flown)
    left = set()
    for row in rows:
        opts = [mask(j for j in b if j not in flown) for b in row]
        if not opts:
            return None
        row_ = minimal_options(opts)
        if row_ != (0,):
            left.add(row_)
    jobs, _, _ = processing_search(tuple(sorted(left)), fee, C.PRICE_CAP)
    chosen = sorted(set(bits(jobs)) | flown)
    return sum(fee[j] for j in chosen), chosen


def plan(sc, policy="a", paid=0, price_seconds=PRICE_SECONDS, count_seconds=COUNT_SECONDS, price=True):
    """REFLY without a flight limit: the fewest new trips, then the price at that count. policy 'a' is REFLY (stored
    frames may be reprocessed), 'c' is flying again (new images only).

    The flight count comes from the paper's count program and is exact. The price comes from the paper's price
    program; with no new trip the panels split into groups that share no job and each group is priced on its own.
    Where the program is still open when its time is up, the plan comes from the paper's price search and the
    solver's lower bound is kept. Panels without a valid pair under the policy are reported in `empty` and left out.
    Every plan is checked on the independently rebuilt views."""
    started = time.perf_counter()
    rows, empty = S.panels(sc, paid, LOSS, policy)
    trips = {t["job"] for t in sc["trips"]}
    fee = [q["cost"] for q in sc["jobs"]]
    out = dict(policy=policy, empty=empty, panels=sc["n"] - len(empty), flights=None, price=None, jobs=None,
               proved=False, bound=None, options=sum(len(r) for r in rows))
    out["compile_seconds"] = round(time.perf_counter() - started, 3)
    count = program(S.projected(rows, trips), trips, {j: 1 for j in trips}, seconds=count_seconds)
    out["count_seconds"] = round(time.perf_counter() - started, 3)
    if count["status"] != "optimal":
        # Time ran out before the count was proved: the fewest flights lie between the solver's bound and the best
        # plan the program found.
        low = None if count["bound"] is None else max(0, int(math.ceil(count["bound"] - 1e-6)))
        return dict(out, status="count open", seconds=out["count_seconds"], flights_at_least=low,
                    flights_found=count["value"])
    k = count["value"]
    out.update(flights=k, flights_at_least=k, flights_found=k)
    if not price:
        return dict(out, status="count proved", seconds=out["count_seconds"])
    if k == 0:
        # No trip may be flown, so options that need one can never carry weight; they are left out of the program.
        rows = tuple(sorted({tuple(b for b in row if not trips.intersection(b)) for row in rows}))
        assert all(rows)
        groups, fixed = groups_of(rows), None
    else:
        groups, fixed = [rows], k
    jobs, value, bound, proved = set(), 0, 0.0, True
    for i, group in enumerate(groups):
        left = price_seconds - (time.perf_counter() - started - out["count_seconds"])
        bill = program(group, trips, fee, fixed=fixed, seconds=max(1.0, left / (len(groups) - i)))
        best = None if bill["jobs"] is None else (bill["value"], bill["jobs"])
        if bill["status"] != "optimal":
            proved = False
            found = search_price(group, fee) if fixed is None else greedy_at(group, fee, trips, count["jobs"])
            if found is not None and (best is None or found[0] < best[0]):
                best = found
        if best is None:
            return dict(out, status="price open", seconds=round(time.perf_counter() - started, 3))
        value += best[0]
        jobs |= set(best[1])
        bound += bill["bound"] if bill["bound"] is not None else 0.0
    jobs = sorted(jobs)
    assert sum(fee[j] for j in jobs) == value
    out.update(bound=round(bound / C.COST_SCALE, 2), proved=proved, groups=len(groups),
               seconds=round(time.perf_counter() - started, 3))
    keep, blocked = S.state(sc, paid, LOSS, policy)
    extra = mask(jobs)
    assert not extra & (paid | blocked)
    whole = drop_panels(sc, [s for s in range(sc["n"]) if s not in set(empty)]) if empty else sc
    assert verify_plan(whole, LOSS, keep | extra), "the plan fails the independent check"
    assert sum(sc["jobs"][j]["kind"] == "trip" for j in jobs) == k
    return dict(out, status="optimal" if proved else "best found", price=value / C.COST_SCALE, jobs=jobs)


def flights_floor(r):
    """The flights a plan needs at least: its proved count, or the solver's lower bound while the count is open."""
    return r["flights"] if r.get("flights") is not None else r.get("flights_at_least")


def flights_text(r):
    """The flights of a plan in words, for the summary and the diagram."""
    if r.get("flights") is not None:
        return f"{r['flights']} flights"
    if r.get("flights_at_least") is None:
        return "flight count open"
    return f"at least {r['flights_at_least']} flights"


def greedy_at(rows, fee, trips, flown):
    """A plan at the proved flight count when the price program ran out of time: the trips of the count program are
    flown and the processing jobs come from the paper's price search."""
    flown = set(flown)
    usable = []
    for row in rows:
        opts = tuple(b for b in row if trips.intersection(b) <= flown)
        if not opts:
            return None
        usable.append(opts)
    return search_price(usable, fee, flown)


def greedy(sc, paid=0):
    """The paper's trip-aware greedy without a flight limit, with REFLY's permissions."""
    started = time.perf_counter()
    keep, blocked = S.state(sc, paid, LOSS, "a")
    P = greedy_rows(sc, LOSS, keep, blocked)
    if P["n_infeasible"]:
        return dict(status="no pair", flights=None, price=None, jobs=None, seconds=round(time.perf_counter() - started, 3))
    extra = greedy_start(RepairIndex(P), keep, blocked, None, 0)
    seconds = round(time.perf_counter() - started, 3)
    if extra is None:
        return dict(status="none", flights=None, price=None, jobs=None, seconds=seconds)
    assert verify_plan(sc, LOSS, keep | extra)
    jobs = sorted(bits(extra))
    return dict(status="found", flights=sum(sc["jobs"][j]["kind"] == "trip" for j in jobs),
                price=sum(sc["jobs"][j]["cost"] for j in jobs) / C.COST_SCALE, jobs=jobs, seconds=seconds)


def every_frame(sc):
    useful = [k for k in range(sc["n_hist"]) if sc["kept"][k] and sc["vis"][k].any()]
    return dict(frames=len(useful), price=len(useful) * FEE)


def reference_milp(sc, seconds=MILP_SECONDS):
    """The MILP of the paper's larger-farm study, which builds the raw pairs on its own."""
    started = time.perf_counter()
    size = K.milp_size(sc)
    if size > K.MILP_PAIRS:
        return dict(mip_status=f"not run ({size:,} pair variables)", seconds=0.0, pair_variables=size)
    keep, blocked = S.state(sc, 0, LOSS, "a")
    rec = binary(sc, LOSS, keep, blocked, seconds=seconds, flight_limit=len(sc["trips"]))
    return dict(rec, seconds=round(time.perf_counter() - started, 3), pair_variables=size)


def frames_of(sc, jobs):
    return K.frames_in(sc, jobs or [])


def plan_table(sc, refly, fly, gre, milp_rec):
    """M2: REFLY's plan next to greedy, reprocessing every frame, flying again and the MILP. new_flights is a proved
    count (or the count of a method that proves nothing); flights_at_least is the lower bound of the count program,
    given for REFLY and flying again only; flights_best_found is the count of the best plan the method found."""
    def row(name, r):
        stored, trips = frames_of(sc, r.get("jobs"))
        return dict(method=name, status=r["status"], frames_reprocessed=len(stored) if r.get("jobs") else None,
                    new_flights=r.get("flights"), flights_at_least=r.get("flights_at_least"),
                    flights_best_found=r.get("flights_found", r.get("flights")), price=r.get("price"),
                    price_proved=r.get("proved"), lower_bound=r.get("bound"), seconds=r.get("seconds"),
                    seconds_to_flight_count=r.get("count_seconds"), panels=r.get("panels", sc["n"]),
                    panels_without_pair=len(r.get("empty", [])))
    rows = [row("REFLY", refly), row("Trip-aware greedy", gre)]
    e = every_frame(sc)
    rows.append(dict(method="Reprocess every frame", status="valid", frames_reprocessed=e["frames"], new_flights=0,
                     flights_at_least=None, flights_best_found=0,
                     price=e["price"], price_proved=None, lower_bound=None, seconds=0.0, seconds_to_flight_count=None,
                     panels=sc["n"], panels_without_pair=0))
    rows.append(row("Flying again", fly))
    m = dict(status=milp_rec["mip_status"], seconds=milp_rec["seconds"])
    if "mip_jobs" in milp_rec:
        m.update(jobs=milp_rec["mip_jobs"], flights=milp_rec.get("mip_trips"),
                 price=milp_rec["mip_cost"] / C.COST_SCALE, proved=milp_rec["mip_status"] == "optimal")
    rows.append(row("MILP", m))
    return rows


# ----------------------------------------------------------------------------- M3: replay in rounds
def replay(sc, maps, first, run_b, seconds=PRICE_SECONDS):
    """Run P1 on the planned stored frames. Views it does not recover are removed and REFLY replans for the panels
    still open, with the frames already processed kept, for up to ROUNDS rounds."""
    case = dict(sc, vis=sc["vis"].copy(), check_vis=sc["check_vis"].copy())
    jobs = case["jobs"]
    proc_of = {j["raw"]: i for i, j in enumerate(jobs) if j["kind"] == "proc" and j["parent"] < 0}
    processed, views, rounds = [], {}, []
    added = first["jobs"]
    for rnd in range(1, ROUNDS + 1):
        stored, trips = K.frames_in(case, added)
        new = [k for k in stored if k not in processed]
        run_b([(case["raws"][k]["group"], case["raws"][k]["frame"]) for k in new])
        for k in new:
            views[k] = K.recovered(case, maps, k)
        processed += new
        ok = K.confirmed(case, processed, views)
        planned = sum(int(case["vis"][k].sum()) for k in new)
        got = sum(len(views[k]) for k in new)
        rounds.append(dict(round=rnd, frames_added=len(new), frames_total=len(processed), trips_planned=len(trips),
                           views_planned=planned, views_recovered=got, panels_confirmed=len(ok), panels=sc["n"],
                           cost=sum(jobs[proc_of[k]]["cost"] for k in processed) / C.COST_SCALE))
        for k in new:
            for s in np.flatnonzero(case["vis"][k]):
                if int(s) not in views[k]:
                    case["vis"][k, s] = False
                    case["check_vis"][k, s] = False
        open_panels = [s for s in range(sc["n"]) if s not in ok]
        if not open_panels or rnd == ROUNDS:
            break
        paid = mask(proc_of[k] for k in processed)
        sub = drop_panels(case, open_panels)
        live, lost = coverable(sub, paid)
        rounds[-1]["panels_without_option"] = len(lost)
        if not live:
            break
        result = plan(drop_panels(sub, live), "a", paid, price_seconds=seconds)
        if not result.get("jobs"):
            break
        added = result["jobs"]
        if not [k for k in K.frames_in(case, added)[0] if k not in processed]:
            break
    return rounds, processed, views


# ----------------------------------------------------------------------------- M4: fewer stored frames
def kept_frames(n_hist, share, draw):
    rng = np.random.default_rng(seed_of(SEED, "kept", share, draw))
    keep = np.zeros(n_hist, bool)
    keep[rng.choice(n_hist, size=int(round(share * n_hist)), replace=False)] = True
    return keep


def draw_path(share, draw):
    return STORE / "draws" / f"kept_{int(round(share * 100)):03d}_{draw:02d}.json"


def one_draw(geo, share, draw, fly_flights, seconds=DRAW_SECONDS):
    """One draw of M4: REFLY's exact flight count and the flights of greedy, with `share` of the stored frames kept."""
    keep = kept_frames(geo["n_hist"], share, draw)
    sc = economy(geo, keep)
    r = plan(sc, "a", count_seconds=seconds, price=False)
    lost = set(r["empty"])
    g = greedy(drop_panels(sc, [s for s in range(sc["n"]) if s not in lost]) if lost else sc)
    return dict(share_kept=share, draw=draw, frames_kept=int(keep.sum()), panels=sc["n"] - len(lost),
                panels_left_out=len(lost), refly_status=r["status"], refly_flights=r["flights"],
                refly_flights_at_least=r.get("flights_at_least"), refly_flights_found=r.get("flights_found"),
                seconds_to_flight_count=r.get("count_seconds"),
                greedy_status=g["status"], greedy_flights=g["flights"], greedy_price=g["price"],
                flying_again_flights=fly_flights)


def draw_key(geo, share, draw, fly_flights, seconds):
    """What a saved draw depends on: the engine, the panels, the stored views and the draw itself."""
    import hashlib
    body = json.dumps([E.sha(C.SRC / "real_plant_full.py"), [(p["a"], p["b"]) for p in geo["panels"]],
                       int(geo["n_hist"]), int(geo["vis"].sum()), share, draw, fly_flights, seconds])
    return hashlib.sha256(body.encode()).hexdigest()


def run_draw(args):
    """One draw, saved on Drive as it finishes; a saved draw is reused only for the same engine and case."""
    geo, share, draw, fly_flights, seconds = args
    path = draw_path(share, draw)
    key = draw_key(geo, share, draw, fly_flights, seconds)
    if path.exists():
        saved = json.loads(path.read_text())
        if saved.get("key") == key:
            return saved["row"]
    row = one_draw(geo, share, draw, fly_flights, seconds)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(dict(key=key, row=row)))
    tmp.replace(path)
    return json.loads(path.read_text())["row"]


_GEO = None


def _forked(args):
    share, draw, fly_flights, seconds = args
    return run_draw((_GEO, share, draw, fly_flights, seconds))


def conditions(geo, fly_flights, workers=1, seconds=DRAW_SECONDS, shares=SHARES, draws=DRAWS):
    """M4 over all shares and draws; finished draws are read back from Drive."""
    global _GEO
    todo = [(share, draw, fly_flights, seconds) for share in shares for draw in range(draws)]
    if workers > 1:
        import multiprocessing as mp
        _GEO = geo
        with mp.get_context("fork").Pool(workers) as pool:
            rows = pool.map(_forked, todo, chunksize=1)
        _GEO = None
    else:
        rows = [run_draw((geo, *t)) for t in todo]
    return sorted(rows, key=lambda r: (-r["share_kept"], r["draw"]))


def condition_table(rows, main, fly, gre):
    """One line per share of stored frames kept: flights of REFLY, greedy and flying again."""
    def line(share, refly, gr, left_out):
        both = [(a, b) for a, b in zip(refly, gr) if a is not None and b is not None]
        f = [a for a in refly if a is not None]
        g = [b for b in gr if b is not None]
        return dict(share_kept=share, draws=len(refly), refly_flights_mean=round(float(np.mean(f)), 2) if f else None,
                    refly_flights_min=min(f) if f else None, refly_flights_max=max(f) if f else None,
                    refly_count_open=sum(a is None for a in refly),
                    greedy_flights_mean=round(float(np.mean(g)), 2) if g else None,
                    greedy_without_plan=sum(b is None for b in gr),
                    greedy_more_flights=sum(b > a for a, b in both),
                    greedy_extra_flights=sum(b - a for a, b in both),
                    flying_again_flights=fly["flights"], flying_again_at_least=floor,
                    flights_saved_mean=round(floor - float(np.mean(f)), 2) if f and floor is not None else None,
                    panels_left_out_max=left_out)
    floor = flights_floor(fly)             # with an open count the saving is measured from the lower bound
    out = [line(1.0, [main["flights"]], [gre["flights"]], 0)]
    for share in sorted({r["share_kept"] for r in rows}, reverse=True):
        part = [r for r in rows if r["share_kept"] == share]
        out.append(line(share, [r["refly_flights"] for r in part], [r["greedy_flights"] for r in part],
                        max(r["panels_left_out"] for r in part)))
    return out


# ----------------------------------------------------------------------------- figures in the house style
CLIPPED = {}


def clipped(fig):
    """Texts that reach past the edge of the figure."""
    import matplotlib.text
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    box = fig.bbox
    out = []
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_visible() or not t.get_text().strip():
            continue
        b = t.get_window_extent(renderer)
        if b.x0 < box.x0 - 1 or b.x1 > box.x1 + 1 or b.y0 < box.y0 - 1 or b.y1 > box.y1 + 1:
            out.append(t.get_text())
    return out


def finish(fig, name):
    import house_figures as H
    CLIPPED[name] = clipped(fig)
    return H.finish(fig, name)


def gpu_ready():
    """True when the session has a GPU (asked of the driver, so that torch is not loaded before the worker pool)."""
    import shutil
    import subprocess
    tool = shutil.which("nvidia-smi")
    return bool(tool) and subprocess.run([tool], capture_output=True).returncode == 0


def figure_case(sc, maps, processed, views, example):
    """A: the plant after the replay. B: one reprocessed frame with the planned views and the P1 outlines."""
    import cv2
    import house_figures as H
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    H.style()
    ok = K.confirmed(sc, processed, views)
    fig = plt.figure(figsize=(H.WIDTH, 3.55))
    ax = fig.add_axes([0.085, 0.27, 0.50, 0.60])
    for s in range(sc["n"]):
        ring = sc["corners"][SURVEY][s][:, :2]
        ax.add_patch(Polygon(ring, closed=True, facecolor=H.BLUE if s in ok else H.RED, edgecolor="none", zorder=2))
    for s in range(sc["n"]):
        if s not in ok:
            c = sc["centre"][s]
            ax.plot(c[0], c[1], "o", ms=9, mfc="none", mec=H.RED, mew=1.2, zorder=5)
    for k in processed:
        p = sc["pos"][k]
        ax.plot(p[0], p[1], "o" if sc["raws"][k]["cam"] == 0 else "s", ms=1.9, color=H.ORANGE, mew=0, zorder=4)
    ax.set_aspect("equal")
    ax.set_anchor("N")
    ax.autoscale_view()
    ax.set_xlabel("east (m)")
    ax.set_ylabel("north (m)")
    group, frame = sc["raws"][example]["group"], sc["raws"][example]["frame"]
    img = cv2.imread(str(K.frame_path(group, frame)), cv2.IMREAD_ANYDEPTH)
    bx = fig.add_axes([0.63, 0.27, 0.355, 0.60])
    bx.imshow(K.thermal_to_rgb(img)[..., 0], cmap="gray")
    outlines, _ = K.load_outlines(group, frame)
    for o in outlines:
        cnts, _ = cv2.findContours(o.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            c = c[:, 0, :]
            bx.plot(np.r_[c[:, 0], c[0, 0]], np.r_[c[:, 1], c[0, 1]], color=H.ORANGE, lw=0.7)
    fr = maps[group]["frames"][frame]
    for s in np.flatnonzero(sc["vis"][example]):
        pix, _, _ = K.project(fr, sc["corners"][group][s])
        hull = cv2.convexHull(np.round(pix).astype(np.int32))[:, 0, :]
        bx.plot(np.r_[hull[:, 0], hull[0, 0]], np.r_[hull[:, 1], hull[0, 1]], color=H.BLUE, lw=0.7, ls="--")
    bx.set_xlim(0, img.shape[1] - 1)
    bx.set_ylim(img.shape[0] - 1, 0)
    bx.set_anchor("N")
    bx.set_xticks([])
    bx.set_yticks([])
    bx.set_xlabel(f"a stored frame of camera {CAMERA_OF[group]}")
    for side in bx.spines.values():
        side.set_visible(False)
    fig.canvas.draw()                     # the two panels differ in height, so both titles sit at one height of the page
    for axes, letter, text, color, x in ((ax, "A", "The plant after the replay", H.BLUE, 0.02),
                                         (bx, "B", "One reprocessed frame", H.ORANGE, 0.03)):
        pos = axes.get_position()
        H.title(axes, letter, text, color=color, x=x, y=(0.925 - pos.y0) / pos.height)
    H.key(fig, [("tile", H.BLUE, "panel confirmed"), ("tile", H.RED, "panel not confirmed"),
                ("o", H.ORANGE, "reprocessed frame, camera A", H.ORANGE, 4), ("s", H.ORANGE, "reprocessed frame, camera B", H.ORANGE, 4),
                ("line", H.BLUE, "planned view", "--"), ("line", H.ORANGE, "outline from P1")], ncol=3, y=0.012)
    return finish(fig, "real_plant_full")


def figure_steps(n):
    """The steps of the real-plant case as a banded diagram. n: the numbers shown in the boxes."""
    import house_figures as H
    Hh = 46
    fig, ax = H.canvas(Hh)
    y0, y1 = 24.5, 45.0
    xs = [(1, 24.5), (25.7, 49.2), (50.4, 74.2), (75.4, 99)]
    # row 1: from the scans to the REFLY case
    H.panel(ax, xs[0][0], xs[0][1], y0, y1, "1", "Two thermal scans", H.LBLUE, H.BLUE, fs=9)
    H.drone(ax, 7.0, 35.2, s=0.8, color=H.DBLUE)
    H.drone(ax, 18.5, 35.2, s=0.8, color=H.DBLUE)
    H.txt(ax, 7.0, 31.0, "camera A", fs=8, color=H.DBLUE)
    H.txt(ax, 18.5, 31.0, "camera B", fs=8, color=H.DBLUE)
    H.txt(ax, 12.75, 27.2, f"{n['frames_all']:,} frames of\none plant, flown twice", fs=8, color=H.DBLUE)
    H.arrow(ax, (24.6, 35), (25.6, 35))
    H.panel(ax, xs[1][0], xs[1][1], y0, y1, "2", "PV-Hawk maps", H.LCYAN, H.CYAN, fs=9)
    for k in range(3):
        H.solar(ax, 31.0 + 5.6 * k, 36.2, w=4.2, h=2.2, color=H.DCYAN, fc=H.WHITE)
    H.camera(ax, 37.4, 31.6, s=0.8, color=H.DCYAN)
    H.txt(ax, 37.4, 27.2, f"modules and {n['frames_stored']:,}\ncamera positions", fs=8, color=H.DCYAN)
    H.arrow(ax, (49.3, 35), (50.3, 35))
    H.panel(ax, xs[2][0], xs[2][1], y0, y1, "3", "Panels", H.LGREEN, H.GREEN, fs=9)
    for k in range(4):
        H.tile(ax, 54.2 + 4.4 * k, 35.6, 3.6, 2.2, H.WHITE, ec=H.DGREEN, lw=0.8, r=0.3)
        H.tile(ax, 54.2 + 4.4 * k, 31.4, 3.6, 2.2, H.WHITE, ec=H.DGREEN, lw=0.8, r=0.3)
        ax.plot([56.0 + 4.4 * k] * 2, [33.7, 35.5], color=H.DGREEN, lw=0.9, zorder=3)
    H.txt(ax, 62.3, 27.2, f"same line and position\nin both maps: {n['panels']:,}", fs=8, color=H.DGREEN)
    H.arrow(ax, (74.3, 35), (75.3, 35))
    H.panel(ax, xs[3][0], xs[3][1], y0, y1, "4", "REFLY case", H.LAMBER, H.AMBER, fs=9)
    H.stack(ax, 80.4, 35.2, n=3, ec=H.DAMBER)
    H.chip(ax, 89.0, 35.8, s=2.8, color=H.DAMBER, label="P0", fs=8)
    H.chip(ax, 94.2, 35.8, s=2.8, color=H.DAMBER, label="P1", fs=8)
    H.txt(ax, 87.2, 29.0, f"stored frames with P0\nproducts, P1 at 2 per frame,\n{n['trips']} candidate trips", fs=8,
          color=H.DAMBER)
    # down and back along row 2
    ax.plot([87.2, 87.2], [24.5, 22.9], color=H.INK, lw=1.1, zorder=4)
    H.arrow(ax, (87.2, 22.9), (87.2, 21.6))
    y2, y3 = 1.0, 21.5
    H.panel(ax, xs[3][0], xs[3][1], y2, y3, "5", "P0 is revoked", H.LRED, H.RED, fs=9)
    H.chip(ax, 81.5, 11.6, s=3.2, color=H.DRED, label="P0", fs=8)
    H.cross(ax, 81.5, 11.6, s=2.0, color=H.RED, lw=1.8, z=9)
    for k in range(2):
        H.page(ax, 89.5 + 3.6 * k, 11.8, w=2.6, h=3.2, ec=H.DRED, struck=True)
    H.txt(ax, 87.2, 4.6, "every P0 product\nis discarded", fs=8, color=H.DRED)
    H.arrow(ax, (75.3, 11.5), (74.3, 11.5))
    H.panel(ax, xs[2][0], xs[2][1], y2, y3, "6", "REFLY plans", H.LPURPLE, H.PURPLE, fs=9)
    H.badge(ax, 55.6, 13.6, str(n["flights"]), H.DPURPLE, r=1.9, fs=9)
    H.txt(ax, 58.4, 13.6, "new flights", fs=8, color=H.DPURPLE, ha="left")
    H.stack(ax, 54.6, 8.4, n=2, ec=H.DPURPLE)
    H.txt(ax, 58.4, 8.9, f"{n['frames_plan']} stored frames\nto reprocess", fs=8, color=H.DPURPLE, ha="left")
    again = (f"flying again: {n['fly_flights']:,} flights" if n.get("fly_flights") is not None
             else f"flying again:\nat least {n['fly_at_least']:,} flights")
    H.txt(ax, 62.3, 3.6, again, fs=8, color=H.DPURPLE)
    H.arrow(ax, (50.3, 11.5), (49.3, 11.5))
    H.panel(ax, xs[1][0], xs[1][1], y2, y3, "7", "P1 on real frames", H.LORANGE, H.ORANGE, fs=9)
    H.photo(ax, 31.2, 11.6, w=4.2, h=3.2, ec=H.DORANGE)
    H.arrow(ax, (34.0, 11.6), (36.4, 11.6), color=H.DORANGE, lw=1.0, ms=7)
    for k in range(2):
        for j in range(2):
            H.tile(ax, 37.2 + 3.4 * k, 9.2 + 2.8 * j, 2.8, 2.2, H.WHITE, ec=H.DORANGE, lw=1.0, r=0.3)
    H.txt(ax, 37.4, 4.6, f"{n['views_recovered']:,} of {n['views_planned']:,}\nplanned views recovered", fs=8,
          color=H.DORANGE)
    H.arrow(ax, (25.6, 11.5), (24.6, 11.5))
    H.panel(ax, xs[0][0], xs[0][1], y2, y3, "8", "Panels confirmed", H.LGREEN, H.GREEN, fs=9)
    H.solar(ax, 8.0, 11.8, w=4.6, h=2.6, color=H.DGREEN, fc=H.WHITE)
    H.check(ax, 14.6, 11.8, s=1.5, color=H.GREEN, lw=2.2)
    H.txt(ax, 12.75, 4.6, f"{n['confirmed']:,} of {n['panels']:,}\nwith two recovered views", fs=8, color=H.DGREEN)
    return finish(fig, "real_plant_steps")


# ----------------------------------------------------------------------------- records
def stop_record(reason, info=None):
    """The record of a run that a stop rule ended before the case was built."""
    decision = dict(gate=dict(go=False, reason=reason), matching=info)
    lines = ["# Real plant, the whole plant (notebook 19)", "", f"- **Stop**: {reason}."]
    return decision, lines, [f"Stop: {reason}."]


def step_numbers(sc, refly, fly, rounds, frames_all):
    """The numbers shown in the diagram of the steps."""
    first, last = rounds[0], rounds[-1]
    return dict(frames_all=frames_all, frames_stored=sc["n_hist"], panels=sc["n"], trips=len(sc["trips"]),
                flights=refly["flights"], frames_plan=len(frames_of(sc, refly["jobs"])[0]),
                fly_flights=fly["flights"], fly_at_least=flights_floor(fly),
                views_recovered=first["views_recovered"],
                views_planned=first["views_planned"], confirmed=last["panels_confirmed"])


def row_flights(r):
    """The flights of one line of the plan table in words."""
    if r["new_flights"] is not None:
        return f"new flights {r['new_flights']}"
    if r.get("flights_at_least") is None:
        return "flight count open"
    found = r.get("flights_best_found")
    return (f"new flights at least {r['flights_at_least']} (count open"
            + (f"; the best plan found needs {found})" if found is not None else ")"))


def summarise(info, old, spacing, thermal, decision_gate, geo, m1, plan_rows, rounds, second, service, table):
    """Decision record and summary text, written from the results only."""
    decision = dict(matching=info, notebook_18_pairs=old, spacing_check=spacing, thermal_check=thermal,
                    gate=decision_gate, case=geo["record"], panels=geo["n"])
    lines = ["# Real plant, the whole plant (notebook 19)", "",
             f"- Matching: {info['panels']} panels, the same line and position in both maps ({info['modules_A']} modules "
             f"of camera A, {info['modules_B']} of camera B, {info['lines']} lines of {info['per_line']}); "
             f"{info['only_A']} modules of camera A and {info['only_B']} of camera B have no partner.",
             f"- Notebook 18's rule: of its {old['pairs']} pairs, {old['same_module']} join the same module, "
             f"{old['neighbour']} join a module with its neighbour and {old['other']} are other mismatches.",
             f"- Spacing check: best shift 0 on {spacing['best_shift_0']} of {spacing['lines']} complete lines; mean "
             f"correlation by shift {spacing['mean']}.",
             f"- Thermal check: best shift 0 on {thermal['best_shift_0']} of {thermal['lines']} lines; mean correlation "
             f"by shift {thermal['mean']}; decisive: {thermal['decisive']}. Gate: "
             f"**{'go' if decision_gate['go'] else 'stop'}**, {decision_gate['reason']}.",
             f"- Stored frames: {geo['record']['frames_A']} of camera A and {geo['record']['frames_B']} of camera B. "
             f"Camera A positions carried into the map of camera B: distance left {geo['record']['fit_left_median_m']} m "
             f"(median), {geo['record']['fit_left_p90_m']} m (90th percentile). Views on which the engine and OpenCV "
             f"disagree: {geo['record']['views_disagree']}. Candidate trips: {geo['record']['trips']}."]
    if not decision_gate["go"]:
        return decision, lines, [f"Stop: {decision_gate['reason']}."]
    both = next(r for r in m1 if r["scan"] == "both")
    refly = plan_rows[0]
    by = {r["method"]: r for r in plan_rows}
    first = rounds[0] if rounds else {}
    last = rounds[-1] if rounds else {}
    decision.update(views_precision=both["precision"], views_recall=both["recall"], plan=plan_rows,
                    replay=dict(rounds=len(rounds), views_planned_round1=first.get("views_planned"),
                                views_recovered_round1=first.get("views_recovered"),
                                panels_confirmed=last.get("panels_confirmed"), frames=last.get("frames_total"),
                                cost=last.get("cost")),
                    second_way=None if second is None else dict(rounds=len(second),
                                                                panels_confirmed=second[-1]["panels_confirmed"]),
                    service_p1=service, fewer_stored_frames=table)
    lines += [f"- M1: {both['views_with_detection']} of {both['views']} views counted by the rule have a real "
              f"detection ({both['precision']:.1%}); the rule counts {both['recall']:.1%} of the "
              f"{both['detections']} real detections.",
              f"- M2: REFLY needs {refly['new_flights']} new flights (count proved in "
              f"{refly['seconds_to_flight_count']} s) and reprocesses {refly['frames_reprocessed']} frames for "
              f"{refly['price']} ({'proved' if refly['price_proved'] else 'best found'}; lower bound "
              f"{refly['lower_bound']}); whole plan in {refly['seconds']} s."]
    for name in ("Trip-aware greedy", "Reprocess every frame", "Flying again", "MILP"):
        r = by[name]
        lines.append(f"  - {name}: {r['status']}, {row_flights(r)}, frames {r['frames_reprocessed']}, "
                     f"price {r['price']}" + (f", {r['panels_without_pair']} panels without a pair"
                                              if r["panels_without_pair"] else "") + ".")
    if rounds:
        lines.append(f"- M3: round 1 recovered {first['views_recovered']} of {first['views_planned']} planned views; "
                     f"after {len(rounds)} round(s) {last['panels_confirmed']} of {last['panels']} panels are confirmed "
                     f"with {last['frames_total']} frames reprocessed (cost {last['cost']}).")
    if second is not None:
        lines.append(f"- Second way of running P1: {second[-1]['panels_confirmed']} panels confirmed after "
                     f"{len(second)} round(s).")
    for r in table:
        lines.append(f"- M4, {r['share_kept']:.2f} of the stored frames kept ({r['draws']} draw(s)): REFLY "
                     f"{r['refly_flights_mean']} flights on average ({r['refly_flights_min']} to "
                     f"{r['refly_flights_max']}), greedy {r['greedy_flights_mean']} "
                     f"(more than REFLY in {r['greedy_more_flights']} draw(s), {r['greedy_extra_flights']} extra "
                     f"flights in all), flying again "
                     + (f"{r['flying_again_flights']}." if r["flying_again_flights"] is not None
                        else f"at least {r['flying_again_at_least']}."))
    log = [f"Panels {geo['n']} by line and position (notebook 18's rule: {old['same_module']} of {old['pairs']} pairs "
           f"the same module); thermal check decisive {thermal['decisive']} at shift {thermal['best_shift']}; "
           f"REFLY {refly['new_flights']} flights, {refly['frames_reprocessed']} frames, price {refly['price']}; "
           f"flying again: {row_flights(by['Flying again'])}; replay {last.get('panels_confirmed')} of "
           f"{last.get('panels')} panels confirmed in {len(rounds)} round(s)."]
    return decision, lines, log


def publish(tables, summary_lines, figures, decision):
    REPORTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, rows in tables.items():
        if not rows:
            continue
        path = REPORTS / name
        fields = list(dict.fromkeys(k for r in rows for k in r))
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows([{k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()} for r in rows])
        files[path.relative_to(C.REPO_DIR).as_posix()] = path
    path = REPORTS / "decision.json"
    E.write_json(path, decision)
    files[path.relative_to(C.REPO_DIR).as_posix()] = path
    for stem, made in figures.items():
        for ext, data in made.items():
            path = FIGURES / f"{stem}.{ext}"
            path.write_bytes(data)
            files[path.relative_to(C.REPO_DIR).as_posix()] = path
    path = REPORTS / "summary.md"
    path.write_text("\n".join(summary_lines) + "\n")
    files[path.relative_to(C.REPO_DIR).as_posix()] = path
    index = {k: E.sha(v) for k, v in sorted(files.items())}
    E.write_json(REPORTS / "checksums.json", index)
    return index


def verify():
    index = json.loads((REPORTS / "checksums.json").read_text())
    return all(E.sha(C.REPO_DIR / k) == v for k, v in index.items())


def log_decision(lines):
    marker = "<!-- real-plant-19 -->"
    text = C.DESIGN_LOG.read_text()
    entry = "\n".join([marker, "## Notebook 19: the real plant as a whole", ""] + lines) + "\n"
    if marker in text:
        text = text[:text.index(marker)].rstrip() + "\n\n" + entry
    else:
        text = text.rstrip() + "\n\n" + entry
    C.DESIGN_LOG.write_text(text)


INDEX_MARK = "<!-- manuscript-19 -->"
INDEX = """## The manuscript's tables and figures

The table numbers at the top of this page follow notebook 10. The manuscript now numbers its tables and figures as
below; each line names the records that hold the numbers.

- **Table 1.** Planning outcomes at two seconds. [CSV](../reports/10_evidence/tables/T1_planners.csv)
- **Table 2.** Incremental work on the paired successes. [CSV](../reports/10_evidence/tables/T2_savings.csv)
- **Table 3.** Larger farms without a flight limit. [CSV](../reports/11_scale/no_limit.csv)
- **Table 4.** Refusal groups in both studies. [CSV](../reports/13_refusal_groups/census_table.csv)
- **Table 5.** Answers on the larger farms by method. [Two-flight limit](../reports/11_scale/two_flight.csv) · [No limit](../reports/11_scale/no_limit.csv) · [Timed again with refusal groups](../reports/13_refusal_groups/summary.md)
- **Table 6.** Verified completions under simulated failures. [CSV](../reports/10_evidence/tables/T5_execution.csv)
- **Table 7.** The real plant after P0 is revoked: the plans and the replay. [Plans](../reports/19_real_plant_full/plan.csv) · [Replay](../reports/19_real_plant_full/replay.csv)
- **Table 8.** The real plant with fewer stored frames. [Summary](../reports/19_real_plant_full/fewer_frames.csv) · [Draws](../reports/19_real_plant_full/draws.csv)
- **Table S1.** Service withdrawals by farm design. [Per-farm records](../reports/06_confirmation/service_farms.csv)
- **Table S2.** Planning times and proof status. [CSV](../reports/10_evidence/tables/S2_timing.csv)
- **Table S3.** Changing one flight rule at a time. [CSV](../reports/10_evidence/tables/T4_sensitivity.csv)
- **Table S4.** Charges on all cases and joint completions. [CSV](../reports/10_evidence/tables/T6_charges.csv)
- **Figures 1 to 7.** As listed above (notebook 15).
- **Figure 8.** The steps of the real-plant case. [PDF](../figures/19_real_plant_full/real_plant_steps.pdf) · [PNG](../figures/19_real_plant_full/real_plant_steps.png)
- **Figure 9.** The real plant after the replay. [PDF](../figures/19_real_plant_full/real_plant_full.pdf) · [PNG](../figures/19_real_plant_full/real_plant_full.png)

Real-plant records: [notebook 17, the maps](../reports/17_real_plant_map/summary.md) · [notebook 18, first case](../reports/18_real_plant_case/summary.md) · [notebook 19, the whole plant](../reports/19_real_plant_full/summary.md). Notebook 18 paired modules by nearest centre; notebook 19 shows that this joined most modules with their neighbour and replaces its panel results.
"""


def update_index():
    text = EVIDENCE.read_text()
    entry = INDEX_MARK + "\n\n" + INDEX
    if INDEX_MARK in text:
        text = text[:text.index(INDEX_MARK)].rstrip() + "\n\n" + entry
    else:
        text = text.rstrip() + "\n\n" + entry
    EVIDENCE.write_text(text)
