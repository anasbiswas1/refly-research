"""Notebook 17 engine. PV Hawk on both real scans: segmentation, tracking, camera positions and module positions.

Each scan is one PV Hawk group and runs step by step inside the PV Hawk image (see real_plant_env). After each
step its output folders are archived on Drive, so a new session restores finished steps and continues.
"""
import os
import csv
import json
import math
import time
import pickle
import shutil
import tarfile
import zipfile
import subprocess
from io import BytesIO
from pathlib import Path
import numpy as np
import config as C
import real_plant_env as E

STAGE = "17_real_plant_map"
REPORTS, FIGURES = C.REPORTS / STAGE, C.FIGURES / STAGE
STORE = C.DATA / STAGE
WORK = E.LOCAL.parent / STAGE / "workdir"
PROTOCOL = C.DOCS / "real_plant_17.md"

GROUPS = (("double_rows", "A"), ("single_rows", "B"))
CAM = "calibration/camera_8hz/parameters"
SETTINGS = {"prepare_opensfm": {"select_frames_mode": "gps_visual"},
            "opensfm": {"matching_gps_distance": 15, "align_method": "orientation_prior",
                        "align_orientation_prior": "vertical"}}
OPENSFM = ("opensfm_extract_metadata", "opensfm_detect_features", "opensfm_match_features",
           "opensfm_create_tracks", "opensfm_reconstruct")
# (step, PV Hawk tasks, output folders inside the group, file that must exist afterwards)
STEPS = (
    ("interpolate_gps", ("interpolate_gps",), ("splitted/gps",), "splitted/gps/gps_orig.json"),
    ("segment", ("segment_pv_modules",), ("segmented",), "segmented/rois"),
    ("track", ("track_pv_modules",), ("tracking",), "tracking/tracks.csv"),
    ("quadrilaterals", ("compute_pv_module_quadrilaterals",), ("quadrilaterals",), "quadrilaterals/quadrilaterals.pkl"),
    ("prepare_opensfm", ("prepare_opensfm",), ("mapping",), "mapping/cluster_000000/config.yaml"),
    ("opensfm", OPENSFM, ("mapping",), "mapping/cluster_000000/reconstruction.json"),
    ("triangulate", ("triangulate_pv_modules",), ("mapping",), "mapping/module_corners.pkl"),
    ("refine", ("refine_triangulation",), ("mapping",), "mapping/module_geolocations_refined.geojson"),
)
MIN_REGISTERED = 0.80
MIN_MODULES = 100


# ----------------------------------------------------------------------------- pipeline
def config_text(group, tasks):
    """PV Hawk's config.yml for one group, as in its documentation for several sectors."""
    scan = dict(GROUPS)[group]
    lines = ["---", "plant_name: REFLY real plant", "groups:", f"- name: {group}", f"  cam_params_dir: {CAM}",
             "  ir_or_rgb: ir", "  clusters:", "  - cluster_idx: 0", "    frame_idx_start: 0",
             f"    frame_idx_end: {E.FRAMES[scan]}", "  settings:"]
    for section, values in SETTINGS.items():
        lines.append(f"    {section}:")
        lines += [f"      {k}: {str(v).lower() if isinstance(v, bool) else v}" for k, v in values.items()]
    lines.append("tasks:")
    lines += [f"  - {t}" for t in tasks]
    return "\n".join(lines) + "\n"


def done_path(group, step):
    return STORE / "done" / f"{group}__{step}.json"


def archive_path(group, step):
    return STORE / "archives" / f"{group}__{step}.tar"


def prepare_group(group):
    """Unpack the scan into the PV Hawk working folder on local disk."""
    scan = dict(GROUPS)[group]
    root = WORK / group
    frames = root / "splitted" / "radiometric"
    if not (frames.is_dir() and len(list(frames.glob("*.tiff"))) == E.FRAMES[scan]):
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True)
        with zipfile.ZipFile(E.RAW / E.SCANS[scan]) as z:
            z.extractall(root)
    assert len(list(frames.glob("*.tiff"))) == E.FRAMES[scan]
    return root


def restore(group, step):
    """Unpack a finished step from Drive into the local working folder, once per session."""
    flag = WORK / group / f".restored_{step}"
    if flag.exists():
        return
    with tarfile.open(archive_path(group, step)) as t:
        t.extractall(WORK / group)
    flag.write_text("")


def save(group, step, outputs, record):
    archive = archive_path(group, step)
    archive.parent.mkdir(parents=True, exist_ok=True)
    local = WORK / f".{group}__{step}.tar"
    # Many small files: the archive is built on local disk and copied to Drive in one piece.
    with tarfile.open(local, "w") as t:
        for rel in outputs:
            t.add(WORK / group / rel, arcname=rel)
    part = archive.with_suffix(".part")
    shutil.copyfile(local, part)
    local.unlink()
    part.replace(archive)
    record = dict(record, archive_bytes=archive.stat().st_size, archive_sha256=E.sha(archive))
    E.write_json(done_path(group, step), record)
    (WORK / group / f".restored_{step}").write_text("")
    return record


def runner(command, log, env):
    """Run one udocker command, streaming its log to local disk. Returns the exit code."""
    with open(log, "w") as out:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
                                bufsize=1, errors="replace")
        for line in proc.stdout:
            out.write(line)
            if "INFO" in line or "Error" in line or "Traceback" in line:
                print("   ", line.rstrip()[:200], flush=True)
        return proc.wait()


RUN = runner          # replaced in the offline tests


def run_step(group, step, tasks, outputs, expect):
    (WORK / "config.yml").write_text(config_text(group, tasks))
    logs = STORE / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    local_log = WORK / f"{group}__{step}.log"
    command = ["udocker", "--allow-root", "run", f"--workdir={E.INSIDE}", "--env=TF_CPP_MIN_LOG_LEVEL=2",
               f"--volume={WORK}:/workdir", E.CONTAINER, "/bin/bash", "-c", "python main.py /workdir 2>&1"]
    env = dict(os.environ, UDOCKER_DIR=str(E.UDOCKER_DIR))
    started = time.perf_counter()
    code = RUN(command, local_log, env)
    minutes = round((time.perf_counter() - started) / 60, 2)
    shutil.copy2(local_log, logs / local_log.name)
    target = WORK / group / expect
    ok = code == 0 and target.exists() and (not target.is_dir() or any(target.iterdir()))
    if not ok:
        tail = "".join(local_log.read_text(errors="replace").splitlines(True)[-40:])
        raise RuntimeError(f"{group} {step} stopped (exit code {code}, {expect} missing). Last lines:\n{tail}")
    return dict(group=group, step=step, tasks=list(tasks), minutes=minutes,
                finished=time.strftime("%Y-%m-%dT%H:%M:%S"))


def run_all():
    """Run or resume every step of both scans. Returns the step records in order."""
    records = []
    for group, _ in GROUPS:
        prepare_group(group)
        for step, tasks, outputs, expect in STEPS:
            if done_path(group, step).exists():
                restore(group, step)
                rec = json.loads(done_path(group, step).read_text())
                print(f"{group} {step}: restored ({rec['minutes']} min when it ran)")
            else:
                print(f"{group} {step}: running", flush=True)
                rec = save(group, step, outputs, run_step(group, step, tasks, outputs, expect))
                print(f"{group} {step}: finished in {rec['minutes']} min", flush=True)
            records.append(rec)
    return records


# ----------------------------------------------------------------------------- results
def load_pickle(path):
    with open(path, "rb") as f:
        return pickle.load(f)


def reconstruction_summary(root):
    recs = json.loads((root / "mapping" / "cluster_000000" / "reconstruction.json").read_text())
    selected = len(list((root / "mapping" / "cluster_000000" / "images").glob("*.jpg")))
    sizes = sorted((len(r["shots"]) for r in recs), reverse=True)
    return dict(keyframes_selected=selected, reconstructions=len(recs), keyframes_largest=sizes[0] if sizes else 0,
                keyframes_registered=sum(sizes), points_largest=len(max(recs, key=lambda r: len(r["shots"]))["points"])
                if recs else 0)


def scan_summary(group):
    root = WORK / group
    scan = dict(GROUPS)[group]
    rois = sorted((root / "segmented" / "rois").glob("*.csv"))
    detections = [sum(1 for _ in open(f)) for f in rois]
    with open(root / "tracking" / "tracks.csv") as f:
        tracks = [row for row in csv.reader(f) if row]
    ids = [row[2] for row in tracks]
    lengths = np.bincount(np.unique(ids, return_inverse=True)[1]) if ids else np.array([0])
    corners = load_pickle(root / "mapping" / "module_corners.pkl")
    refined = load_pickle(root / "mapping" / "modules_refined.pkl")
    geo = json.loads((root / "mapping" / "module_geolocations_refined.geojson").read_text())
    polygons = [f for f in geo["features"] if f["geometry"]["type"] == "Polygon"]
    out = dict(scan=scan, group=group, frames=E.FRAMES[scan], frames_segmented=len(rois),
               frames_with_detections=sum(d > 0 for d in detections), detections=sum(detections),
               tracks=len(set(ids)), median_track_frames=float(np.median(lengths)),
               modules_triangulated=len(corners), modules_refined=len(refined.get("corners", {})),
               module_polygons=len(polygons))
    out.update(reconstruction_summary(root))
    out["registered_share"] = round(out["keyframes_largest"] / max(out["keyframes_selected"], 1), 3)
    return out


def module_centres(group):
    """Module centres of one scan in metres east and north of a common origin, from the refined geolocations."""
    geo = json.loads((WORK / group / "mapping" / "module_geolocations_refined.geojson").read_text())
    out = {}
    for f in geo["features"]:
        if f["geometry"]["type"] == "Polygon":
            ring = np.asarray(f["geometry"]["coordinates"][0], float)[:4]
            out[f["properties"]["track_id"]] = ring
    return out


LAT0, LON0 = 49.6129, 10.1802     # near the plant; a common origin for both scans


def to_metres(lonlat):
    lonlat = np.asarray(lonlat, float)
    east = (lonlat[..., 0] - LON0) * 111_320.0 * math.cos(math.radians(LAT0))
    north = (lonlat[..., 1] - LAT0) * 111_320.0
    return np.stack([east, north], axis=-1)


def cross_scan_offsets():
    a = {k: to_metres(v[:, :2]).mean(0) for k, v in module_centres("double_rows").items()}
    b = {k: to_metres(v[:, :2]).mean(0) for k, v in module_centres("single_rows").items()}
    if not a or not b:
        return dict(matched=0)
    pa, pb = np.array(list(a.values())), np.array(list(b.values()))
    d = np.sqrt(((pa[:, None, :] - pb[None, :, :]) ** 2).sum(-1)).min(1)
    return dict(matched=len(pa), median_m=round(float(np.median(d)), 3), p90_m=round(float(np.percentile(d, 90)), 3),
                max_m=round(float(d.max()), 3))


def gate(summaries):
    reasons = []
    for s in summaries:
        if s["registered_share"] < MIN_REGISTERED:
            reasons.append(f"scan {s['scan']}: the largest reconstruction holds {s['keyframes_largest']} of "
                           f"{s['keyframes_selected']} keyframes")
        if s["modules_refined"] < MIN_MODULES:
            reasons.append(f"scan {s['scan']}: {s['modules_refined']} modules refined")
    return dict(go=not reasons, reasons=reasons, min_registered=MIN_REGISTERED, min_modules=MIN_MODULES)


def camera_track(group):
    """Camera centres of the largest reconstruction, in the same metres as the modules (via GPS of each shot)."""
    recs = json.loads((WORK / group / "mapping" / "cluster_000000" / "reconstruction.json").read_text())
    if not recs:
        return np.zeros((0, 2))
    rec = max(recs, key=lambda r: len(r["shots"]))
    ref = rec.get("reference_lla", {})
    lat0, lon0 = ref.get("latitude", LAT0), ref.get("longitude", LON0)
    pts = []
    for name in sorted(rec["shots"]):
        s = rec["shots"][name]
        R = rotation(s["rotation"])
        c = -R.T @ np.asarray(s["translation"], float)
        lon = lon0 + c[0] / (111_320.0 * math.cos(math.radians(lat0)))
        lat = lat0 + c[1] / 111_320.0
        pts.append((lon, lat))
    return to_metres(np.asarray(pts))


def rotation(v):
    v = np.asarray(v, float)
    theta = np.linalg.norm(v)
    if theta < 1e-12:
        return np.eye(3)
    k = v / theta
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(theta) * K + (1 - math.cos(theta)) * K @ K


def figure():
    """Both scans on one map: module outlines and camera positions of each reconstruction."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    import house_figures as H
    H.style()
    fig, axes = plt.subplots(1, 2, figsize=(H.WIDTH, 3.6), sharex=True, sharey=True)
    for ax, (group, scan), colour, name in zip(axes, GROUPS, (H.BLUE, H.ORANGE),
                                               ("Scan A (paired rows)", "Scan B (single rows)")):
        for ring in module_centres(group).values():
            ax.add_patch(Polygon(to_metres(ring[:, :2]), closed=True, facecolor=colour, edgecolor="none", alpha=0.75))
        cam = camera_track(group)
        if len(cam):
            ax.plot(cam[:, 0], cam[:, 1], "-", color=H.INK, lw=0.5, alpha=0.7)
            ax.plot(cam[:, 0], cam[:, 1], "o", color=H.INK, ms=1.2)
        ax.set_title(name, loc="left", fontsize=9)
        ax.set_aspect("equal")
        ax.set_xlabel("East (m)")
    axes[0].set_ylabel("North (m)")
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    handles = [Patch(color=H.BLUE, alpha=0.75, label="Modules, scan A"),
               Patch(color=H.ORANGE, alpha=0.75, label="Modules, scan B"),
               Line2D([], [], marker="o", color=H.INK, ms=2, lw=0.5, label="Camera positions (keyframes)")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    out = {}
    for ext in ("png", "pdf"):
        buf = BytesIO()
        fig.savefig(buf, format=ext, dpi=H.DPI, facecolor="white",
                    metadata={"Software": "REFLY"} if ext == "png" else {"Creator": "REFLY", "CreationDate": None})
        out[ext] = buf.getvalue()
    plt.close(fig)
    return out


# ----------------------------------------------------------------------------- release
def publish(records, summaries, offsets, decision, figures):
    REPORTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    files = {}

    def table(name, rows):
        path = REPORTS / name
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows([{k: (json.dumps(v) if isinstance(v, list) else v) for k, v in r.items()} for r in rows])
        files[path.relative_to(C.REPO_DIR).as_posix()] = path

    table("steps.csv", [{k: r[k] for k in ("group", "step", "minutes", "archive_bytes", "archive_sha256")}
                        for r in records])
    table("scans.csv", summaries)
    for group, scan in GROUPS:
        src = WORK / group / "mapping" / "module_geolocations_refined.geojson"
        dst = REPORTS / f"modules_scan_{scan}.geojson"
        shutil.copy2(src, dst)
        files[dst.relative_to(C.REPO_DIR).as_posix()] = dst
    E.write_json(REPORTS / "decision.json", dict(decision, cross_scan=offsets, protocol_sha256=E.sha(PROTOCOL)))
    files["reports/17_real_plant_map/decision.json"] = REPORTS / "decision.json"
    for ext, data in figures.items():
        path = FIGURES / f"real_plant_map.{ext}"
        path.write_bytes(data)
        files[path.relative_to(C.REPO_DIR).as_posix()] = path
    lines = ["# Real plant, PV Hawk on both scans (notebook 17)", "",
             f"Gate for notebook 18: **{'go' if decision['go'] else 'no-go'}**.", ""]
    lines += [f"- {r}" for r in decision["reasons"]] or ["- Both reconstructions hold at least 80 in 100 keyframes and "
                                                         "both scans have at least 100 refined modules."]
    lines += ["", "| Measure | Scan A | Scan B |", "|---|---:|---:|"]
    for key in ("frames", "frames_with_detections", "detections", "tracks", "keyframes_selected",
                "keyframes_largest", "reconstructions", "modules_triangulated", "modules_refined"):
        lines.append(f"| {key.replace('_', ' ')} | {summaries[0][key]} | {summaries[1][key]} |")
    if offsets.get("matched"):
        lines += ["", f"Nearest module centre of scan B for each of the {offsets['matched']} modules of scan A: median "
                  f"{offsets['median_m']} m, 90th percentile {offsets['p90_m']} m (GPS alignment only)."]
    lines += ["", "Step times (min): " + ", ".join(f"{r['group']} {r['step']} {r['minutes']}" for r in records)]
    (REPORTS / "summary.md").write_text("\n".join(lines) + "\n")
    files["reports/17_real_plant_map/summary.md"] = REPORTS / "summary.md"
    index = {name: E.sha(path) for name, path in sorted(files.items())}
    E.write_json(REPORTS / "checksums.json", dict(stage=STAGE, files=index))
    return index


def verify():
    idx = json.loads((REPORTS / "checksums.json").read_text())
    return {n: E.sha(C.REPO_DIR / n) for n in idx["files"]} == idx["files"]


def log_decision(decision, summaries):
    marker = "<!-- real-plant-17 -->"
    old = C.DESIGN_LOG.read_text()
    if marker not in old:
        a, b = summaries
        note = (f"## Real plant, PV Hawk on both scans\n\n{marker}\n\n[Results](../reports/17_real_plant_map/summary.md): "
                f"PV Hawk ran unchanged on both public scans. Scan A: {a['modules_refined']} modules refined, "
                f"{a['keyframes_largest']} of {a['keyframes_selected']} keyframes in the largest reconstruction. Scan B: "
                f"{b['modules_refined']} modules, {b['keyframes_largest']} of {b['keyframes_selected']} keyframes. Gate for "
                f"notebook 18: {'go' if decision['go'] else 'no-go'}.\n")
        C.DESIGN_LOG.write_text(old.rstrip() + "\n\n" + note)
    assert C.DESIGN_LOG.read_text().count(marker) == 1
