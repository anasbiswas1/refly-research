"""Notebook 18 engine. REFLY on the real plant.

The PV Hawk maps of the two scans (notebook 17) become one REFLY case. Modules found in both maps are the panels,
the keyframes of the two flights are the stored images of two cameras, the PV Hawk detector is service A and
Segment Anything is service B. Service A is revoked, REFLY plans the recovery, and service B is then run on the
planned frames to check with the real images which planned views it really recovers.
"""
import os
import sys
import csv
import json
import math
import time
import pickle
import shutil
import subprocess
import urllib.request
from io import BytesIO
from pathlib import Path
import numpy as np
import config as C
import real_plant_env as E
import real_plant_map as M
from scene import LOSSES, unit, seed_of
from compile import compile_scene, LO, HI
from repair import RepairIndex, repair, obstruction, route_frontier, price_routes, bits, mask
from verify import strict_ok
from agent import lost_jobs
from milp import direct_milp
from baselines import greedy_repair

STAGE = "18_real_plant_case"
REPORTS, FIGURES = C.REPORTS / STAGE, C.FIGURES / STAGE
STORE = C.DATA / STAGE
PROTOCOL = C.DOCS / "real_plant_18.md"

FLIGHTS = (("double_rows", "A", 0), ("single_rows", "B", 1))     # PV Hawk group, scan, REFLY camera
SURVEY = "single_rows"                                           # the map that holds the panels
LOSS = LOSSES.index("P0")                                        # service A, the PV Hawk detector
SVC_A, SVC_B = 0, 1
FEE_B = 2.0                       # service B fee per frame: the middle REFLY processing fee
DISPATCH = float(C.DISPATCH_FEES[1])
COST = C.CFG["cost"]
TRIPS = C.CFG["trips"]
BLOCK_M = C.CFG["trips"]["block"][1] * C.CFG["panel"]["dx"]     # 4 panels x 2.2 m along a row
MAX_INC = C.CFG["camera"]["max_incidence"]
COS_INC = math.cos(math.radians(MAX_INC))
MATCH_M = 0.5                     # mutual nearest module centres closer than this are one panel
ROW_GAP_M = 1.5                   # a gap this wide across the rows starts a new row
IOU_MIN = 0.5                     # a service B outline recovers a view at this overlap
FILL_MIN, ASPECT_MAX = 0.75, 3.0  # module-shaped outline: fills its rectangle, not a long strip
ROUNDS = 3
MILP_SECONDS = 120
SAM_MODEL = "vit_h"
SAM_FILE = "sam_vit_h_4b8939.pth"
SAM_URL = "https://dl.fbaipublicfiles.com/segment_anything/" + SAM_FILE
SAM_MD5_PREFIX = "4b8939"         # Segment Anything names its checkpoints by the start of their MD5
SAM_PACKAGE = "segment-anything==1.0"
WAYS = {"default": dict(scale=1, points_per_side=32), "enlarged": dict(scale=2, points_per_side=64)}
WAY = "default"                   # the second way runs only if the first recovers fewer than half the views
LAT0, LON0 = M.LAT0, M.LON0
EARTH = 111_320.0


# ----------------------------------------------------------------------------- maps
def load_pickle(path):
    with open(path, "rb") as f:
        return pickle.load(f)


def restore_outputs():
    """Bring the PV Hawk outputs of notebook 17 back to local disk (frames, tracks, map)."""
    for group, _, _ in FLIGHTS:
        M.prepare_group(group)
        for step in ("track", "quadrilaterals", "refine"):
            assert M.done_path(group, step).exists(), f"notebook 17 has not finished {group} {step}"
            M.restore(group, step)


def offset(origin):
    """Plant frame (metres east, north, up of LAT0, LON0) minus the map's own topocentric frame."""
    lat, lon, alt = origin
    return np.array([(lon - LON0) * EARTH * math.cos(math.radians(LAT0)), (lat - LAT0) * EARTH, alt])


def rodrigues(v):
    return M.rotation(v)


def plane_normal(corners):
    c = corners - corners.mean(0)
    n = np.linalg.svd(c)[2][-1]
    return n if n[2] > 0 else -n


def load_map(group):
    """Keyframe cameras, modules and detections of one scan, in the plant frame."""
    root = M.WORK / group
    mapping = root / "mapping"
    shift = offset(load_pickle(mapping / "reference_lla.pkl"))
    graph = load_pickle(mapping / "pose_graph.pkl")
    frames = {}
    for name in sorted(graph.nodes):
        node = graph.nodes[name]
        pose = np.asarray(node["pose"], float)
        world_from_cam = rodrigues(pose[:3])
        frames[name] = dict(R=world_from_cam.T, centre=pose[3:] + shift,
                            K=np.asarray(node["camera_matrix"], float),
                            dist=np.asarray(node["dist_coeffs"], float).ravel())
    corners = {k: np.asarray(v, float)[:4] + shift for k, v in load_pickle(mapping / "modules_refined.pkl")["corners"].items()}
    merged = load_pickle(mapping / "merged_modules.pkl") if (mapping / "merged_modules.pkl").exists() else []
    owner = {k: k for k in corners}
    for group_ids in merged:
        keep = [t for t in group_ids if t in corners]
        for t in group_ids:
            if keep:
                owner[t] = keep[0]
    seen = {}
    with open(root / "tracking" / "tracks.csv") as f:
        for row in csv.reader(f):
            if row and row[2] in owner:
                seen.setdefault(row[0], set()).add(owner[row[2]])
    width, height = image_size(group)
    return dict(group=group, frames=frames, corners=corners, seen=seen, width=width, height=height)


def image_size(group):
    recs = json.loads((M.WORK / group / "mapping" / "cluster_000000" / "reconstruction.json").read_text())
    cam = list(recs[0]["cameras"].values())[0]
    return int(cam["width"]), int(cam["height"])


def project(frame, points):
    """Pixel positions of plant-frame points in a raw (distorted) frame, as OpenCV's projectPoints does.
    Returns pixels, depth and the undistorted pixels (to reject points far outside the image)."""
    cam = (np.asarray(points, float) - frame["centre"]) @ frame["R"].T
    z = cam[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        x, y = cam[:, 0] / z, cam[:, 1] / z
    k1, k2, p1, p2, k3 = (list(frame["dist"]) + [0.0] * 5)[:5]
    r2 = x * x + y * y
    radial = 1 + k1 * r2 + k2 * r2 ** 2 + k3 * r2 ** 3
    xd = x * radial + 2 * p1 * x * y + p2 * (r2 + 2 * x * x)
    yd = y * radial + p1 * (r2 + 2 * y * y) + 2 * p2 * x * y
    K = frame["K"]
    pix = np.c_[K[0, 0] * xd + K[0, 2], K[1, 1] * yd + K[1, 2]]
    pinhole = np.c_[K[0, 0] * x + K[0, 2], K[1, 1] * y + K[1, 2]]
    return pix, z, pinhole


def view_rule(frame, corners, normals, width, height):
    """REFLY's view rule with the real camera: all four corners inside the real image, in front of the camera,
    and the module seen at most MAX_INC degrees from its normal. corners: panels x 4 x 3."""
    n = corners.shape[0]
    pix, z, pin = project(frame, corners.reshape(-1, 3))
    pix, z, pin = pix.reshape(n, 4, 2), z.reshape(n, 4), pin.reshape(n, 4, 2)
    inside = ((z > 0).all(1) & (pix[..., 0] >= 0).all(1) & (pix[..., 0] <= width - 1).all(1)
              & (pix[..., 1] >= 0).all(1) & (pix[..., 1] <= height - 1).all(1)
              & (np.abs(pin[..., 0] - width / 2) <= width).all(1) & (np.abs(pin[..., 1] - height / 2) <= height).all(1))
    to_cam = frame["centre"] - corners.mean(1)
    cos = (to_cam * normals).sum(1) / np.linalg.norm(to_cam, axis=1)
    return inside & (cos >= COS_INC)


# ----------------------------------------------------------------------------- panels
def join(a_centres, b_centres, rounds=8):
    """Translation that overlays map A's module centres on map B's: closest points from the GPS start, with a
    shrinking match radius. Returns the shift (A + shift = B) and the mutual nearest pairs within MATCH_M."""
    a, b = np.asarray(a_centres, float), np.asarray(b_centres, float)
    shift = np.zeros(3)
    for radius in np.geomspace(3.0, MATCH_M, rounds):
        d = np.linalg.norm((a + shift)[:, None, :2] - b[None, :, :2], axis=2)
        j = d.argmin(1)
        close = d[np.arange(len(a)), j] <= radius
        if close.sum() < 3:
            break
        shift = shift + np.median(b[j[close]] - (a[close] + shift), axis=0)
    d = np.linalg.norm((a + shift)[:, None, :2] - b[None, :, :2], axis=2)
    ab, ba = d.argmin(1), d.argmin(0)
    pairs = [(i, int(ab[i])) for i in range(len(a)) if ba[ab[i]] == i and d[i, ab[i]] <= MATCH_M]
    resid = [float(np.linalg.norm(a[i] + shift - b[k])) for i, k in pairs]
    return shift, pairs, resid


def build_panels(maps):
    A, B = maps["double_rows"], maps["single_rows"]
    ka, kb = sorted(A["corners"]), sorted(B["corners"])
    ca = np.array([A["corners"][k].mean(0) for k in ka])
    cb = np.array([B["corners"][k].mean(0) for k in kb])
    shift, pairs, resid = join(ca, cb)
    panels = [dict(a=ka[i], b=kb[k]) for i, k in pairs]
    info = dict(modules_A=len(ka), modules_B=len(kb), matched=len(panels),
                shift_east_m=round(float(shift[0]), 3), shift_north_m=round(float(shift[1]), 3),
                shift_up_m=round(float(shift[2]), 3),
                residual_median_m=round(float(np.median(resid)), 3) if resid else None,
                residual_p90_m=round(float(np.percentile(resid, 90)), 3) if resid else None)
    return panels, shift, info


# ----------------------------------------------------------------------------- the REFLY case
def rows_of(centres, facing):
    """Row index of every panel, plus the row direction: rows run across the direction the modules face."""
    across = unit(np.array([facing[0], facing[1], 0.0]))
    along = np.array([-across[1], across[0], 0.0])
    w = centres @ across
    order = np.argsort(w)
    row = np.zeros(len(w), int)
    k = 0
    for prev, cur in zip(order[:-1], order[1:]):
        if w[cur] - w[prev] > ROW_GAP_M:
            k += 1
        row[cur] = k
    return row, along, across


def trip_catalogue(corners, centres, normals):
    """REFLY's trip rule over the real rows: one trip per camera per block (one row, BLOCK_M along it), with
    TRIPS['shots'] shots spread along the block, standing off on the side the modules face."""
    facing = unit(normals.mean(0))
    row, along, across = rows_of(centres, facing)
    u = centres @ along
    blocks = {}
    for p in range(len(centres)):
        blocks.setdefault((int(row[p]), int(math.floor((u[p] - u.min()) / BLOCK_M))), []).append(p)
    top = corners[..., 2].max()
    front = (centres @ across).max()
    home = along * float((u.min() + u.max()) / 2) + across * (front + 5.0)
    home[2] = top + 5.0
    trips = []
    for key in sorted(blocks):
        members = blocks[key]
        centre = centres[members].mean(0)
        for cam in (0, 1):
            rng = np.random.default_rng(seed_of("refly-real-plant", key, cam))
            back, alt = rng.uniform(*TRIPS["back"]), rng.uniform(*TRIPS["alt"])
            shots = []
            for lat in np.linspace(-TRIPS["lateral"], TRIPS["lateral"], TRIPS["shots"]):
                p = centre + along * lat + across * back
                p[:2] += rng.uniform(-TRIPS["jitter"], TRIPS["jitter"], 2)
                p[2] = centre[2] + alt
                shots.append((p, centre))
            route = [home] + [s for s, _ in shots] + [home]
            length = float(sum(np.linalg.norm(b - a) for a, b in zip(route[:-1], route[1:])))
            cost = DISPATCH + COST["per_m"] * length + COST["per_shot"] * len(shots)
            trips.append(dict(block=list(key), cam=cam, shots=shots, cost=cost, members=members))
    return trips, home


def virtual_frame(pos, target, template):
    """A camera at pos looking at target, with the real camera's intrinsics and no distortion."""
    fwd = unit(target - pos)
    right = unit(np.cross(fwd, np.array([0.0, 0.0, 1.0])))
    down = np.cross(fwd, right)
    R = np.vstack([right, down, fwd])
    return dict(R=R, centre=np.asarray(pos, float), K=template["K"], dist=np.zeros(5))


def build_case(maps, panels, shift):
    """The REFLY scene dict: stored keyframes of both flights (service A products, all frames kept), service B
    reprocessing jobs, and the candidate trips."""
    A, B = maps["double_rows"], maps["single_rows"]
    corners = {"double_rows": np.array([A["corners"][p["a"]] for p in panels]),
               "single_rows": np.array([B["corners"][p["b"]] for p in panels])}
    centres = corners[SURVEY].mean(1)
    normals_of = {g: np.array([plane_normal(c) for c in cs]) for g, cs in corners.items()}
    normals = normals_of[SURVEY]
    raws, vis_rows = [], []
    for group, scan, cam in FLIGHTS:
        mp = maps[group]
        move = shift if group == "double_rows" else np.zeros(3)
        for name in sorted(mp["frames"]):
            fr = mp["frames"][name]
            v = view_rule(fr, corners[group], normals_of[group], mp["width"], mp["height"])
            raws.append(dict(cam=cam, pos=fr["centre"] + move, fwd=fr["R"][2], kind="hist", trip=-1,
                             svc0=SVC_A, retained=True, group=group, frame=name))
            vis_rows.append(v)
    n_hist = len(raws)
    trips, home = trip_catalogue(corners[SURVEY], centres, normals)
    template = next(iter(B["frames"].values()))
    jobs, products = [], []
    for k in range(n_hist):
        products.append([(SVC_A, ()), (SVC_B, (len(jobs),))])
        jobs.append(dict(kind="proc", cost=int(round(C.COST_SCALE * FEE_B)), raw=k, svc=SVC_B, parent=-1, trip=-1))
    for t, tr in enumerate(trips):
        tr["job"] = len(jobs)
        jobs.append(dict(kind="trip", cost=int(round(C.COST_SCALE * tr["cost"])), raw=-1, svc=-1, parent=-1, trip=t))
        for pos, target in tr["shots"]:
            fr = virtual_frame(pos, target, template)
            r = len(raws)
            raws.append(dict(cam=tr["cam"], pos=fr["centre"], fwd=fr["R"][2], kind="new", trip=t, svc0=-1,
                             retained=False, group="new", frame=f"trip{t:03d}"))
            vis_rows.append(view_rule(fr, corners[SURVEY], normals, B["width"], B["height"]))
            prods = []
            for s in (SVC_A, SVC_B):
                prods.append((s, (tr["job"], len(jobs))))
                jobs.append(dict(kind="proc", cost=int(round(C.COST_SCALE * FEE_B)), raw=r, svc=s, parent=tr["job"], trip=-1))
            products.append(prods)
    sc = dict(n=len(panels), centre=centres, normal=normals, raws=raws, pos=np.array([r["pos"] for r in raws]),
              trips=trips, jobs=jobs, products=products, vis=np.array(vis_rows, bool), n_hist=n_hist,
              fee_of={SVC_A: FEE_B, SVC_B: FEE_B}, variation=False, corners=corners, home=home)
    return sc


def drop_panels(sc, keep_panels):
    """The same case restricted to some panels."""
    keep_panels = list(keep_panels)
    out = dict(sc, n=len(keep_panels), centre=sc["centre"][keep_panels], normal=sc["normal"][keep_panels],
               vis=sc["vis"][:, keep_panels],
               corners={g: c[keep_panels] for g, c in sc["corners"].items()})
    return out


def coverable(sc):
    """Panels that keep at least one valid pair after service A is revoked (stored frames or new trips)."""
    R = compile_scene(sc, [LOSS])
    bad = {s for s, _ in R["impossible"]}
    return [s for s in range(sc["n"]) if s not in bad], sorted(bad)


# ----------------------------------------------------------------------------- M1: views against detections
def view_check(maps, panels, sc):
    rows = []
    for group, scan, cam in FLIGHTS:
        key = "a" if group == "double_rows" else "b"
        mp = maps[group]
        ids = [p[key] for p in panels]
        hist = [k for k, r in enumerate(sc["raws"][:sc["n_hist"]]) if r["group"] == group]
        tp = fp = fn = 0
        for k in hist:
            seen = mp["seen"].get(sc["raws"][k]["frame"], set())
            real = np.array([i in seen for i in ids])
            rule = sc["vis"][k]
            tp += int((rule & real).sum())
            fp += int((rule & ~real).sum())
            fn += int((~rule & real).sum())
        rows.append(dict(scan=scan, keyframes=len(hist), panels=len(ids), views=tp + fp, detections=tp + fn,
                         views_with_detection=tp,
                         precision=round(tp / max(tp + fp, 1), 4), recall=round(tp / max(tp + fn, 1), 4)))
    tp = sum(r["views_with_detection"] for r in rows)
    rows.append(dict(scan="both", keyframes=sum(r["keyframes"] for r in rows), panels=rows[0]["panels"],
                     views=sum(r["views"] for r in rows), detections=sum(r["detections"] for r in rows),
                     views_with_detection=tp,
                     precision=round(tp / max(sum(r["views"] for r in rows), 1), 4),
                     recall=round(tp / max(sum(r["detections"] for r in rows), 1), 4)))
    return rows


def pair_angles(sc):
    """Angle of every cross-flight pair of stored views of every panel (for the report)."""
    cam = np.array([r["cam"] for r in sc["raws"][:sc["n_hist"]]])
    out = []
    for s in range(sc["n"]):
        seen = np.flatnonzero(sc["vis"][:sc["n_hist"], s])
        a, b = seen[cam[seen] == 0], seen[cam[seen] == 1]
        if len(a) and len(b):
            ra = unit(sc["pos"][a] - sc["centre"][s])
            rb = unit(sc["pos"][b] - sc["centre"][s])
            out.append(np.degrees(np.arccos(np.clip(ra @ rb.T, -1, 1))).ravel())
    return np.concatenate(out) if out else np.zeros(0)


# ----------------------------------------------------------------------------- M2: the plan
def plan(sc, keep=0):
    """REFLY's response to revoking service A, as in the paper: fewest new flights first, then the cheapest
    reprocessing (agent.after_loss), with the two-flight extension when one flight is not enough."""
    started = time.perf_counter()
    R = compile_scene(sc, [LOSS])
    I = RepairIndex(R)
    blocked = lost_jobs(sc, LOSS)
    keep &= ~blocked
    if strict_ok(I, keep):
        return dict(status="already valid", added=[], extra_cost=0, exact=True, trips=0,
                    seconds=round(time.perf_counter() - started, 3)), I
    opt, zero, _ = I.project(keep, blocked)
    forbid = blocked | (I.trips & ~keep) if zero else blocked
    add, closed, _ = repair(I, keep, forbid, cap=C.PRICE_CAP)
    if add is None:
        parts, routes = route_frontier(I, keep, blocked)
        add, closed, _ = price_routes(I, parts, routes, C.PRICE_CAP)
        status = "two flights" if add is not None else "more than two flights"
    else:
        status = "one flight" if add & I.trips else "processing only"
    seconds = round(time.perf_counter() - started, 3)
    if add is None:
        return dict(status=status, added=[], extra_cost=None, exact=closed, trips=None, seconds=seconds), I
    assert not add & blocked and strict_ok(I, keep | add)
    return dict(status=status, added=list(bits(add)), extra_cost=I.cost(add), exact=closed,
                trips=(add & I.trips).bit_count(), seconds=seconds), I


def references(sc, I, result):
    """The exact optimum (MILP), the paper's trip-aware greedy, and reprocessing every stored frame."""
    blocked = lost_jobs(sc, LOSS)
    started = time.perf_counter()
    size = milp_size(sc)
    if size > MILP_PAIRS:
        exact = dict(mip_status=f"not run ({size:,} pair variables)")
    else:
        exact = direct_milp(sc, LOSS, 0, blocked, seconds=MILP_SECONDS)
    exact["seconds"] = round(time.perf_counter() - started, 3)
    exact["pair_variables"] = size
    started = time.perf_counter()
    g = greedy_repair(I, 0, blocked, C.MAX_NEW_FLIGHTS)
    greedy = dict(cost=I.cost(g) if g is not None else None, trips=(g & I.trips).bit_count() if g is not None else None,
                  added=list(bits(g)) if g is not None else [], seconds=round(time.perf_counter() - started, 3))
    useful = [k for k in range(sc["n_hist"]) if sc["vis"][k].any()]
    every = dict(frames=len(useful), cost=len(useful) * int(round(C.COST_SCALE * FEE_B)))
    return dict(exact=exact, greedy=greedy, every=every)


def frames_in(sc, added):
    """Stored frames reprocessed and new trips bought by a set of jobs."""
    jobs = sc["jobs"]
    stored = sorted(jobs[j]["raw"] for j in added if jobs[j]["kind"] == "proc" and jobs[j]["parent"] < 0)
    trips = sorted(jobs[j]["trip"] for j in added if jobs[j]["kind"] == "trip")
    return stored, trips


# ----------------------------------------------------------------------------- service B (Segment Anything)
def file_md5(path):
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def sam_weights(retries=4):
    """Segment Anything's ViT-H checkpoint on Drive (resumed if cut), checked against the MD5 start in its name."""
    dest = STORE / "weights" / SAM_FILE
    dest.parent.mkdir(parents=True, exist_ok=True)
    stamp = dest.with_name(SAM_FILE + ".sha256")
    if dest.exists() and stamp.exists():
        return dest, stamp.read_text().strip()
    part = dest.with_name(SAM_FILE + ".part")
    for attempt in range(retries):
        if part.exists() and file_md5(part).startswith(SAM_MD5_PREFIX):
            break
        have = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(SAM_URL, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(request, timeout=120) as response, open(part, "ab" if have else "wb") as out:
                if have and response.status != 206:
                    out.truncate(0)
                shutil.copyfileobj(response, out, 1 << 24)
        except Exception as error:
            print(f"{SAM_FILE}: attempt {attempt + 1} stopped ({error}); resuming")
            time.sleep(5)
    md5 = file_md5(part)
    assert md5.startswith(SAM_MD5_PREFIX), f"{SAM_FILE} MD5 {md5[:12]} does not match its name"
    digest = E.sha(part)
    part.replace(dest)
    stamp.write_text(digest + "\n")
    return dest, digest


def sam_generator():
    """Service B: Segment Anything's automatic mask generator, on the GPU when there is one."""
    try:
        import segment_anything  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", SAM_PACKAGE], check=True)
    import torch
    from segment_anything import sam_model_registry, SamAutomaticMaskGenerator
    path, digest = sam_weights()
    local = Path("/tmp") / SAM_FILE
    if not local.exists():
        shutil.copyfile(path, local)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    sam = sam_model_registry[SAM_MODEL](checkpoint=str(local)).to(device)
    generator = SamAutomaticMaskGenerator(sam, points_per_side=WAYS[WAY]["points_per_side"])
    return generator, dict(model=SAM_MODEL, checkpoint=SAM_FILE, sha256=digest, device=device,
                           gpu=torch.cuda.get_device_name(0) if device == "cuda" else None,
                           torch=torch.__version__, way=WAY, **WAYS[WAY])


def thermal_to_rgb(img):
    """16-bit thermal frame to 8-bit grey RGB: stretch between the frame's 1st and 99th percentiles."""
    img = np.asarray(img, float)
    lo, hi = np.percentile(img, (1, 99))
    g = np.clip((img - lo) / max(hi - lo, 1e-6) * 255.0, 0, 255).astype(np.uint8)
    return np.dstack([g, g, g])


def module_shaped(masks):
    """Keep outlines that fill their rotated rectangle (FILL_MIN) and are not long strips (ASPECT_MAX)."""
    import cv2
    keep = []
    for m in masks:
        seg = np.asarray(m, bool)
        cnts, _ = cv2.findContours(seg.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        c = max(cnts, key=cv2.contourArea)
        (_, _), (w, h), _ = cv2.minAreaRect(c)
        if min(w, h) < 3:
            continue
        if seg.sum() / (w * h) >= FILL_MIN and max(w, h) / min(w, h) <= ASPECT_MAX:
            keep.append(seg)
    return keep


def sam_path(group, frame):
    return STORE / "sam" / WAY / group / f"{frame}.npz"


def frame_path(group, frame):
    return M.WORK / group / "splitted" / "radiometric" / f"{frame}.tiff"


def run_service_b(items, generator):
    """Service B on stored frames [(group, frame)]: kept outlines saved on Drive, frames already done are skipped."""
    import cv2
    done = 0
    for group, frame in items:
        out = sam_path(group, frame)
        if out.exists():
            continue
        img = cv2.imread(str(frame_path(group, frame)), cv2.IMREAD_ANYDEPTH)
        assert img is not None, f"cannot read {frame_path(group, frame)}"
        rgb = thermal_to_rgb(img)
        scale = WAYS[WAY]["scale"]
        if scale != 1:
            rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        masks = [m["segmentation"] for m in generator.generate(rgb)]
        if scale != 1:
            masks = [cv2.resize(m.astype(np.uint8), (img.shape[1], img.shape[0]),
                                interpolation=cv2.INTER_NEAREST).astype(bool) for m in masks]
        kept = module_shaped(masks)
        out.parent.mkdir(parents=True, exist_ok=True)
        stack = np.array(kept, bool) if kept else np.zeros((0,) + img.shape, bool)
        tmp = out.with_suffix(".part.npz")
        np.savez_compressed(tmp, kept=np.packbits(stack, axis=-1), shape=np.array(stack.shape), total=len(masks))
        tmp.replace(out)
        done += 1
    return done


def load_outlines(group, frame):
    z = np.load(sam_path(group, frame))
    shape = tuple(z["shape"])
    if shape[0] == 0:
        return np.zeros(shape, bool), int(z["total"])
    return np.unpackbits(z["kept"], axis=-1, count=shape[-1]).astype(bool).reshape(shape), int(z["total"])


def recovered(sc, maps, k):
    """Panels whose projected outline in stored frame k is matched by a service B outline (IoU >= IOU_MIN)."""
    import cv2
    raw = sc["raws"][k]
    group, frame = raw["group"], raw["frame"]
    outlines, _ = load_outlines(group, frame)
    out = set()
    if not len(outlines):
        return out
    mp = maps[group]
    fr = mp["frames"][frame]
    for s in np.flatnonzero(sc["vis"][k]):
        pix, _, _ = project(fr, sc["corners"][group][s])
        quad = np.zeros((mp["height"], mp["width"]), np.uint8)
        hull = cv2.convexHull(np.round(pix).astype(np.int32))
        cv2.fillConvexPoly(quad, hull, 1)
        q = quad.astype(bool)
        inter = (outlines & q).sum((1, 2))
        union = outlines.sum((1, 2)) + q.sum() - inter
        if (inter / np.maximum(union, 1)).max() >= IOU_MIN:
            out.add(int(s))
    return out


# ----------------------------------------------------------------------------- M3: replay in rounds
def confirmed(sc, processed, recovered_views):
    """Panels with two recovered views from different flights LO..HI degrees apart."""
    cam = np.array([r["cam"] for r in sc["raws"]])
    by_panel = {}
    for k in processed:
        for s in recovered_views.get(k, ()):
            by_panel.setdefault(s, []).append(k)
    ok = set()
    for s, ks in by_panel.items():
        rays = unit(sc["pos"][ks] - sc["centre"][s])
        ang = np.degrees(np.arccos(np.clip(rays @ rays.T, -1, 1)))
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                if cam[ks[i]] != cam[ks[j]] and LO <= ang[i, j] <= HI:
                    ok.add(s)
                    break
            if s in ok:
                break
    return ok


def replay(sc, maps, first, run_b):
    """Run service B on the planned stored frames. Views it does not recover are removed and REFLY replans for
    the panels still open, with frames already processed kept, for up to ROUNDS rounds."""
    case = dict(sc, vis=sc["vis"].copy())
    jobs = case["jobs"]
    proc_of = {j["raw"]: i for i, j in enumerate(jobs) if j["kind"] == "proc" and j["parent"] < 0}
    processed, views, rounds = [], {}, []
    added = first["added"]
    for rnd in range(1, ROUNDS + 1):
        stored, trips = frames_in(case, added)
        new = [k for k in stored if k not in processed]
        run_b([(case["raws"][k]["group"], case["raws"][k]["frame"]) for k in new])
        for k in new:
            views[k] = recovered(case, maps, k)
        processed += new
        ok = confirmed(case, processed, views)
        planned = sum(int(case["vis"][k].sum()) for k in new)
        got = sum(len(views[k]) for k in new)
        rounds.append(dict(round=rnd, frames_added=len(new), frames_total=len(processed),
                           trips_planned=len(trips), views_planned=planned, views_recovered=got,
                           panels_confirmed=len(ok), panels=sc["n"],
                           cost=sum(jobs[proc_of[k]]["cost"] for k in processed) / C.COST_SCALE))
        for k in new:
            for s in np.flatnonzero(case["vis"][k]):
                if int(s) not in views[k]:
                    case["vis"][k, s] = False
        open_panels = [s for s in range(sc["n"]) if s not in ok]
        if not open_panels or rnd == ROUNDS:
            break
        keep_mask = mask(proc_of[k] for k in processed)
        sub = drop_panels(case, open_panels)
        live, lost = coverable(sub)
        if not live:
            break
        result, _ = plan(drop_panels(sub, live), keep_mask)
        rounds[-1]["panels_without_option"] = len(lost)
        added = result["added"]
        if not [k for k in frames_in(case, added)[0] if k not in processed]:
            break
    return rounds, processed, views


# ----------------------------------------------------------------------------- figure
def figure(sc, maps, processed, views, example):
    """(a) The plant: panels by outcome, reprocessed stored frames. (b) One real frame: the views REFLY planned and
    the outlines service B recovered."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Patch
    from matplotlib.lines import Line2D
    import cv2
    import house_figures as H
    H.style()
    ok = confirmed(sc, processed, views)
    fig = plt.figure(figsize=(H.WIDTH, 3.5))
    ax = fig.add_axes([0.08, 0.25, 0.48, 0.67])
    for s in range(sc["n"]):
        ring = sc["corners"][SURVEY][s][:, :2]
        ax.add_patch(Polygon(ring, closed=True, facecolor=H.BLUE if s in ok else "#c9c9c9", edgecolor="none"))
    for k in processed:
        p = sc["pos"][k]
        ax.plot(p[0], p[1], "o" if sc["raws"][k]["cam"] == 0 else "s", ms=2.2, color=H.ORANGE, mew=0)
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.set_xlabel("East (m)")
    ax.set_ylabel("North (m)")
    ax.set_title("(a) Plant after the replay", loc="left", fontsize=9)
    group, frame = sc["raws"][example]["group"], sc["raws"][example]["frame"]
    img = cv2.imread(str(frame_path(group, frame)), cv2.IMREAD_ANYDEPTH)
    bx = fig.add_axes([0.6, 0.25, 0.38, 0.67])
    bx.imshow(thermal_to_rgb(img)[..., 0], cmap="gray")
    outlines, _ = load_outlines(group, frame)
    for o in outlines:
        cnts, _ = cv2.findContours(o.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            c = c[:, 0, :]
            bx.plot(np.r_[c[:, 0], c[0, 0]], np.r_[c[:, 1], c[0, 1]], color=H.ORANGE, lw=0.6)
    fr = maps[group]["frames"][frame]
    for s in np.flatnonzero(sc["vis"][example]):
        pix, _, _ = project(fr, sc["corners"][group][s])
        hull = cv2.convexHull(np.round(pix).astype(np.int32))[:, 0, :]
        bx.plot(np.r_[hull[:, 0], hull[0, 0]], np.r_[hull[:, 1], hull[0, 1]], color=H.BLUE, lw=0.6, ls="--")
    bx.set_xticks([])
    bx.set_yticks([])
    bx.set_title(f"(b) One reprocessed frame (scan {dict((g, s) for g, s, _ in FLIGHTS)[group]})", loc="left", fontsize=9)
    handles = [Patch(color=H.BLUE, label="Panel confirmed"), Patch(color="#c9c9c9", label="Panel not confirmed"),
               Line2D([], [], marker="o", ls="", color=H.ORANGE, ms=3, label="Reprocessed frame, scan A"),
               Line2D([], [], marker="s", ls="", color=H.ORANGE, ms=3, label="Reprocessed frame, scan B"),
               Line2D([], [], color=H.BLUE, ls="--", lw=0.8, label="Planned view"),
               Line2D([], [], color=H.ORANGE, lw=0.8, label="Service B outline")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=7)
    out = {}
    for ext in ("png", "pdf"):
        buf = BytesIO()
        fig.savefig(buf, format=ext, dpi=H.DPI, facecolor="white",
                    metadata={"Software": "REFLY"} if ext == "png" else {"Creator": "REFLY", "CreationDate": None})
        out[ext] = buf.getvalue()
    plt.close(fig)
    return out


# ----------------------------------------------------------------------------- release
def publish(tables, summary_lines, figures, decision):
    REPORTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, rows in tables.items():
        path = REPORTS / name
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows([{k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()} for r in rows])
        files[path.relative_to(C.REPO_DIR).as_posix()] = path
    path = REPORTS / "decision.json"
    E.write_json(path, decision)
    files[path.relative_to(C.REPO_DIR).as_posix()] = path
    for ext, data in figures.items():
        path = FIGURES / f"real_plant_case.{ext}"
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
    marker = "<!-- real-plant-18 -->"
    text = C.DESIGN_LOG.read_text()
    entry = "\n".join([marker, "## Notebook 18: REFLY on the real plant", ""] + lines) + "\n"
    if marker in text:
        text = text[:text.index(marker)].rstrip() + "\n\n" + entry
    else:
        text = text.rstrip() + "\n\n" + entry
    C.DESIGN_LOG.write_text(text)


# ----------------------------------------------------------------------------- tables
def plan_table(case, result, refs):
    """M2: REFLY's plan next to the exact optimum, the trip-aware greedy and reprocessing every frame."""
    scale = C.COST_SCALE
    stored, trips = frames_in(case, result["added"])
    rows = [dict(method="REFLY", status=result["status"], frames_reprocessed=len(stored), new_flights=len(trips),
                 price=None if result["extra_cost"] is None else result["extra_cost"] / scale,
                 seconds=result["seconds"], exact_search=result["exact"])]
    ex = refs["exact"]
    if "mip_jobs" in ex:
        s, t = frames_in(case, ex["mip_jobs"])
        rows.append(dict(method="Exact optimum (MILP)", status=ex["mip_status"], frames_reprocessed=len(s),
                         new_flights=len(t), price=ex["mip_cost"] / scale, seconds=ex["seconds"], exact_search=None))
    else:
        rows.append(dict(method="Exact optimum (MILP)", status=ex["mip_status"], frames_reprocessed=None,
                         new_flights=None, price=None, seconds=ex.get("seconds"), exact_search=None))
    g = refs["greedy"]
    rows.append(dict(method="Trip-aware greedy", status="found" if g["cost"] is not None else "none",
                     frames_reprocessed=len(frames_in(case, g["added"])[0]) if g["cost"] is not None else None,
                     new_flights=g["trips"],
                     price=None if g["cost"] is None else g["cost"] / scale, seconds=g["seconds"], exact_search=None))
    e = refs["every"]
    rows.append(dict(method="Reprocess every frame", status="valid", frames_reprocessed=e["frames"], new_flights=0,
                     price=e["cost"] / scale, seconds=0.0, exact_search=None))
    return rows


def milp_size(case):
    """Cross-flight pair variables the direct MILP would build (it is skipped above MILP_PAIRS)."""
    cam = np.array([r["cam"] for r in case["raws"]])
    total = 0
    for s in range(case["n"]):
        seen = np.flatnonzero(case["vis"][:, s])
        total += int((cam[seen] == 0).sum()) * int((cam[seen] == 1).sum())
    return total


MILP_PAIRS = 2_000_000


def summarise(join_info, keyframes, lost, n_panels, m1, plan_rows, rounds, second, service):
    """Decision record and summary text, written from the results only."""
    both = next(r for r in m1 if r["scan"] == "both")
    refly = plan_rows[0]
    last = rounds[-1] if rounds else {}
    first = rounds[0] if rounds else {}
    decision = dict(panels=n_panels, panels_without_pair=len(lost), keyframes=keyframes, join=join_info,
                    views_precision=both["precision"], views_recall=both["recall"],
                    plan=dict(status=refly["status"], frames=refly["frames_reprocessed"], flights=refly["new_flights"],
                              price=refly["price"], seconds=refly["seconds"]),
                    replay=dict(rounds=len(rounds), views_planned_round1=first.get("views_planned"),
                                views_recovered_round1=first.get("views_recovered"),
                                panels_confirmed=last.get("panels_confirmed"), frames=last.get("frames_total"),
                                cost=last.get("cost")),
                    second_way=None if second is None else dict(rounds=len(second),
                                                                panels_confirmed=second[-1]["panels_confirmed"]),
                    service_b=service)
    lines = ["# Real plant, REFLY on the PV Hawk maps (notebook 18)", "",
             f"- Panels: {n_panels} modules found in both maps ({join_info['modules_A']} in scan A, "
             f"{join_info['modules_B']} in scan B; median distance after joining {join_info['residual_median_m']} m); "
             f"{len(lost)} more have no valid pair and are left out.",
             f"- Stored frames: {keyframes['A']} keyframes of scan A and {keyframes['B']} of scan B.",
             f"- M1: {both['views_with_detection']} of {both['views']} views counted by the rule have a real "
             f"detection ({both['precision']:.1%}); the rule counts {both['recall']:.1%} of the "
             f"{both['detections']} real detections.",
             f"- M2: {refly['status']}; {refly['frames_reprocessed']} frames reprocessed, {refly['new_flights']} new "
             f"flights, price {refly['price']}, planned in {refly['seconds']} s."]
    for r in plan_rows[1:]:
        lines.append(f"  - {r['method']}: {r['status']}, price {r['price']}, new flights {r['new_flights']}.")
    if rounds:
        lines.append(f"- M3: round 1 recovered {first['views_recovered']} of {first['views_planned']} planned views; "
                     f"after {len(rounds)} round(s) {last['panels_confirmed']} of {last['panels']} panels are confirmed "
                     f"with {last['frames_total']} frames reprocessed (cost {last['cost']}).")
    if second is not None:
        lines.append(f"- Second way of running service B: {second[-1]['panels_confirmed']} panels confirmed after "
                     f"{len(second)} round(s).")
    log = [f"Panels {n_panels}; M1 precision {both['precision']:.3f}, recall {both['recall']:.3f}; "
           f"plan {refly['status']} ({refly['frames_reprocessed']} frames, {refly['new_flights']} flights, "
           f"price {refly['price']}); replay {last.get('panels_confirmed')} of {last.get('panels')} panels confirmed "
           f"in {len(rounds)} round(s)."]
    return decision, lines, log
