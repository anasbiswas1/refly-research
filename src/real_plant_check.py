"""Notebook 16b. The one PV Hawk test that failed in notebook 16: an encoding difference or a pipeline failure?"""
import os
import re
import csv
import json
import math
import shutil
from pathlib import Path
import numpy as np
import cv2
import config as C
import real_plant_env as E

STAGE = "16b_real_plant_check"
REPORTS = C.REPORTS / STAGE
PROTOCOL = C.DOCS / "real_plant_16b.md"
PSNR_MIN = 40.0

# The settings of tests/integration/test_prepare_opensfm.py at the pinned commit.
RUNNER = r'''
import os, sys
sys.path.insert(0, "/pvextractor")
os.chdir("/pvextractor")
from extractor.mapping import prepare_opensfm
data_dir = os.path.join("tests", "integration", "data")
settings = {"select_frames_mode": "gps_visual", "frame_selection_gps_distance": 0.75,
            "frame_selection_visual_distance": 0.15, "orb_nfeatures": 5000, "orb_fast_thres": 12,
            "orb_scale_factor": 1.2, "orb_nlevels": 8, "match_distance_thres": 20.0, "gps_dop": 0.1,
            "output_video_fps": 5.0}
opensfm_settings = {"matching_gps_distance": 15, "processes": 16, "use_altitude_tag": False,
                    "align_method": "orientation_prior", "align_orientation_prior": "vertical"}
cluster = {"cluster_idx": 0, "frame_idx_start": 0, "frame_idx_end": 2541}
prepare_opensfm.run(cluster, os.path.join(data_dir, "splitted"), os.path.join(data_dir, "calibration_params"),
                    sys.argv[1], opensfm_settings, "ir", **settings)
# The rest of the test as written, with the image's own DeepDiff and the test's own file loader.
import json
from deepdiff import DeepDiff
from tests.integration.common import load_file
rows = []
for name in ["exif_overrides.json", "camera_models_overrides.json", "config.yaml"]:
    content, truth = load_file(os.path.join(sys.argv[1], "cluster_000000"),
                               os.path.join(data_dir, "mapping", "cluster_000000"), name)
    diff = DeepDiff(truth, content, math_epsilon=1e-5)
    rows.append(dict(file=name, equal=diff == {}, differences=len(diff), first=str(diff)[:300]))
rows.append(dict(file="selected_images.avi", differences=0, first="",
                 equal="selected_images.avi" in os.listdir(os.path.join(sys.argv[1], "cluster_000000"))))
print("FILES " + json.dumps(rows))
print("RUNNER DONE")
'''


# Before commit a92923e (26 January 2022) the images for OpenSfM were written undistorted.
OLD_SETTING = """
import inspect
import extractor.common as _common
_get_frame = _common.Capture.get_frame
_signature = inspect.signature(_get_frame)
def _undistorted(self, *args, **kwargs):
    # get_next_frame passes undistort by position, so the call is bound before the flag is set.
    bound = _signature.bind(self, *args, **kwargs)
    bound.arguments["undistort"] = True
    return _get_frame(*bound.args, **bound.kwargs)
_common.Capture.get_frame = _undistorted
"""


def run_prepare(undistort=False):
    base = E.LOCAL / ("check16c" if undistort else "check16b")
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True)
    runner = RUNNER.replace("from extractor.mapping import prepare_opensfm",
                            OLD_SETTING + "from extractor.mapping import prepare_opensfm") if undistort else RUNNER
    assert (OLD_SETTING in runner) == undistort
    (base / "runner.py").write_text(runner)
    code, out = E.run_inside("python /check/runner.py /check/out 2>&1", env={"CUDA_VISIBLE_DEVICES": "-1"},
                             binds=[(str(base), "/check")], timeout=3600)
    assert code == 0 and "RUNNER DONE" in out, out[-3000:]
    files = json.loads([x for x in out.splitlines() if x.startswith("FILES ")][-1][6:])
    root = E.container_root()
    truth = root / "pvextractor" / "tests" / "integration" / "data" / "mapping" / "cluster_000000"
    return base / "out" / "cluster_000000", truth, files


def psnr(a, b):
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    return math.inf if mse == 0 else 10 * math.log10(255.0 ** 2 / mse)


def compare_images(out, truth):
    mine = sorted(p.name for p in (out / "images").glob("*.jpg"))
    theirs = sorted(p.name for p in (truth / "images").glob("*.jpg"))
    rows = []
    for name in sorted(set(mine) & set(theirs)):
        a = cv2.imread(str(out / "images" / name), cv2.IMREAD_UNCHANGED)
        b = cv2.imread(str(truth / "images" / name), cv2.IMREAD_UNCHANGED)
        same_bytes = (out / "images" / name).read_bytes() == (truth / "images" / name).read_bytes()
        if a.shape != b.shape:
            rows.append(dict(image=name, same_bytes=same_bytes, shape_ok=False, max_diff=None, share_diff=None, psnr=None))
            continue
        d = np.abs(a.astype(np.int16) - b.astype(np.int16))
        rows.append(dict(image=name, same_bytes=same_bytes, shape_ok=True, max_diff=int(d.max()),
                         share_diff=round(float((d > 0).mean()), 6), psnr=round(psnr(a, b), 2)))
    return dict(same_names=mine == theirs, mine=len(mine), theirs=len(theirs),
                only_mine=sorted(set(mine) - set(theirs)), only_theirs=sorted(set(theirs) - set(mine))), rows


def image_versions():
    code, out = E.run_inside("python -c \"import sys, tensorflow as tf; print(sys.version.split()[0], tf.__version__)\"",
                             env={"CUDA_VISIBLE_DEVICES": "-1", "TF_CPP_MIN_LOG_LEVEL": "3"}, timeout=1800)
    found = re.findall(r"^(\d+\.\d+\.\d+) (\d+\.\d+\.\d+)\s*$", out, re.M) if code == 0 else []
    return dict(python=found[-1][0], tensorflow=found[-1][1]) if found else dict(python="?", tensorflow="?")


def decide(names, images, files, decision16):
    reasons = []
    if not names["same_names"]:
        reasons.append("a different set of frames was selected")
    if not all(f["equal"] for f in files):
        reasons.append("another output of the test differs: " + ", ".join(f["file"] for f in files if not f["equal"]))
    low = [r for r in images if not r["shape_ok"] or r["psnr"] < PSNR_MIN]
    if low or not images:
        reasons.append(f"{len(low)} of {len(images)} images are below {PSNR_MIN:.0f} dB")
    carried = [r for r in decision16["reasons"] if "PV Hawk's own tests" not in r]
    reasons += carried
    return dict(go=not reasons, reasons=reasons, psnr_min=PSNR_MIN, carried_from_16=carried,
                best_hours=decision16["best_hours"], limit_hours=decision16["limit_hours"])


def publish(names, images, files, versions, decision):
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = {}

    def table(name, rows):
        path = REPORTS / name
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        out[name] = path

    table("images.csv", images)
    table("files.csv", files)
    E.write_json(REPORTS / "decision.json", dict(decision, names=names, image_versions=versions,
                                                  protocol_sha256=E.sha(PROTOCOL)))
    out["decision.json"] = REPORTS / "decision.json"
    finite = [r["psnr"] for r in images if r["psnr"] not in (None, math.inf)]
    lines = ["# Real plant, the failing PV Hawk test (notebook 16b)", "",
             f"Amended decision: **{'go' if decision['go'] else 'no-go'}**.", ""]
    lines += [f"- {r}" for r in decision["reasons"]] or [
        "- The same frames were selected, every other output of the test matched, and every image reaches a PSNR of "
        f"at least {PSNR_MIN:.0f} dB against the authors' copy."]
    lines += ["", "## Images", "",
              f"{len(images)} images, {sum(r['same_bytes'] for r in images)} identical byte for byte, largest pixel "
              f"difference {max((r['max_diff'] or 0) for r in images)} grey levels, at most "
              f"{max((r['share_diff'] or 0) for r in images):.4f} of the pixels changed, lowest PSNR "
              f"{min(finite) if finite else 'n/a'} dB."]
    lines += ["", "## Other outputs", ""] + [
        f"- {f['file']}: " + (("present" if f["equal"] else "missing") if f["file"].endswith(".avi")
                               else ("equal" if f["equal"] else "differs")) for f in files]
    lines += ["", f"Image: Python {versions['python']}, TensorFlow {versions['tensorflow']}."]
    (REPORTS / "summary.md").write_text("\n".join(lines) + "\n")
    out["summary.md"] = REPORTS / "summary.md"
    index = {name: E.sha(path) for name, path in sorted(out.items())}
    E.write_json(REPORTS / "checksums.json", dict(stage=STAGE, files=index))
    return index


def verify():
    idx = json.loads((REPORTS / "checksums.json").read_text())
    return {name: E.sha(REPORTS / name) for name in idx["files"]} == idx["files"]


def log_decision(decision):
    marker = "<!-- real-plant-16b -->"
    old = C.DESIGN_LOG.read_text()
    if marker not in old:
        verdict = "go" if decision["go"] else "no-go (" + "; ".join(decision["reasons"]) + ")"
        note = (f"## Real plant, the failing PV Hawk test\n\n{marker}\n\n[Check](../reports/16b_real_plant_check/summary.md): "
                f"the one PV Hawk test that failed in notebook 16 compares JPEG files byte for byte. With the rule "
                f"written before this check (same frames, other outputs equal, every image at least {PSNR_MIN:.0f} dB "
                f"from the authors' copy), the amended decision is {verdict}.\n")
        C.DESIGN_LOG.write_text(old.rstrip() + "\n\n" + note)
    assert C.DESIGN_LOG.read_text().count(marker) == 1


# ----------------------------------------------------------------------------- notebook 16c
CAUSE = C.REPORTS / "16c_real_plant_cause"
CAUSE_PROTOCOL = C.DOCS / "real_plant_16c.md"


def explained(names, images):
    return bool(images) and names["same_names"] and all(
        r["shape_ok"] and (r["same_bytes"] or r["psnr"] >= PSNR_MIN) for r in images)


def publish_cause(names, images, files):
    CAUSE.mkdir(parents=True, exist_ok=True)
    finding = explained(names, images)
    with open(CAUSE / "images.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(images[0]))
        w.writeheader()
        w.writerows(images)
    E.write_json(CAUSE / "finding.json", dict(explained=finding, names=names, files=files, psnr_min=PSNR_MIN,
                                               protocol_sha256=E.sha(CAUSE_PROTOCOL)))
    finite = [r["psnr"] for r in images if r["psnr"] not in (None, math.inf)]
    lines = ["# Real plant, the cause of the failing PV Hawk test (notebook 16c)", "",
             f"Finding: the failing test is **{'explained' if finding else 'not explained'}** by reference images "
             "made before commit a92923e.", "",
             f"With undistort=True: {len(images)} images, {sum(r['same_bytes'] for r in images)} identical byte for "
             f"byte, largest pixel difference {max((r['max_diff'] or 0) for r in images)} grey levels, lowest PSNR "
             f"{min(finite) if finite else 'all identical'}.", "",
             "The no-go decisions of notebooks 16 and 16b stay as they are."]
    (CAUSE / "summary.md").write_text("\n".join(lines) + "\n")
    index = {n: E.sha(CAUSE / n) for n in ("finding.json", "images.csv", "summary.md")}
    E.write_json(CAUSE / "checksums.json", dict(stage="16c_real_plant_cause", files=index))
    marker = "<!-- real-plant-16c -->"
    old = C.DESIGN_LOG.read_text()
    if marker not in old:
        note = (f"## Real plant, cause of the failing PV Hawk test\n\n{marker}\n\n[Finding](../reports/16c_real_plant_cause/summary.md): "
                f"with undistort=True, the setting before PV Hawk commit a92923e (26 January 2022), the images are "
                f"{'the same as' if finding else 'still different from'} the authors' reference images of 20 January 2022. "
                f"The no-go records of notebooks 16 and 16b are unchanged.\n")
        C.DESIGN_LOG.write_text(old.rstrip() + "\n\n" + note)
    assert C.DESIGN_LOG.read_text().count(marker) == 1
    return finding, index


def verify_cause():
    idx = json.loads((CAUSE / "checksums.json").read_text())
    return {n: E.sha(CAUSE / n) for n in idx["files"]} == idx["files"]
