"""Notebook 16 engine. Public data from a real solar plant, and the PV Hawk software in its own image.

The data and the detector come from release v1.0.0 of PV Hawk (Bommes et al., arXiv:2204.02733). PV Hawk
runs in its published Docker image through udocker, because Colab has no Docker daemon. Large files are
kept under data/16_real_plant on Drive; frames and the container live on the runtime's local disk.
"""
import os
import re
import sys
import csv
import json
import math
import time
import shutil
import hashlib
import platform
import subprocess
import urllib.request
import zipfile
from pathlib import Path
import config as C

STAGE = "16_real_plant"
REPORTS, DATA = C.REPORTS / STAGE, C.DATA / STAGE
RAW = DATA / "raw"
LOCAL = Path(os.environ.get("REFLY_LOCAL", "/content/refly_local")) / STAGE
PROTOCOL = C.DOCS / "real_plant_16.md"

RELEASE = "https://github.com/LukasBommes/PV-Hawk/releases/download/v1.0.0/"
FILES = {
    "example_data_double_row.zip": 827_819_368,
    "example_data_single_row.zip": 1_603_268_275,
    "mask_rcnn_pv_modules_0120.h5": 255_859_176,
    "mask_rcnn_pv_modules_rgb_0059.h5": 255_858_144,
}
SCANS = {"A": "example_data_double_row.zip", "B": "example_data_single_row.zip"}
FRAMES = {"A": 2541, "B": 5295}
WEIGHTS = ("mask_rcnn_pv_modules_0120.h5", "mask_rcnn_pv_modules_rgb_0059.h5")

SOURCE_REPO = "https://github.com/LukasBommes/PV-Hawk"
SOURCE_COMMIT = "12f58b419999a52af00ea35dacd79dae652be3f1"
IMAGE = "lubo1994/pv-hawk:v1.0.0"
IMAGE_DIGEST = "sha256:d36c95736e26645aed34173433a9d935f395a4ad1dfd6e087beadc38dc4106cc"
CONTAINER = "pvhawk"
UDOCKER = "1.3.17"
UDOCKER_DIR = Path(os.environ.get("REFLY_UDOCKER_DIR", "/content/udocker"))
INSIDE = "/pvextractor"
MASK_RCNN = INSIDE + "/extractor/segmentation/Mask_RCNN"
# Source parts the container does not need: the compiled OpenSfM stays as the image built it.
SKIP = (".git", "docs", "extractor/mapping/OpenSfM", "calibration/camera_8hz/images_calibration",
        "calibration/camera_30hz/images_calibration")

TIMING_FRAMES = (20, 100)
LIMIT_HOURS = 8.0
TEST_HOURS = 3.0


def sha(path, block=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(block), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


# ----------------------------------------------------------------------------- data
def download(name, retries=4):
    """Download one release file to Drive, resuming a partial file. Returns its record."""
    RAW.mkdir(parents=True, exist_ok=True)
    dest, part, size = RAW / name, RAW / (name + ".part"), FILES[name]
    started = time.perf_counter()
    for attempt in range(retries):
        if dest.exists() and dest.stat().st_size == size:
            break
        have = part.stat().st_size if part.exists() else 0
        if have > size:
            part.unlink()
            have = 0
        request = urllib.request.Request(RELEASE + name, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(request, timeout=120) as response, open(part, "ab" if have else "wb") as out:
                if have and response.status != 206:
                    out.truncate(0)
                shutil.copyfileobj(response, out, 1 << 24)
        except Exception as error:
            print(f"{name}: attempt {attempt + 1} stopped ({error}); resuming")
            time.sleep(5)
            continue
        if part.stat().st_size == size:
            part.replace(dest)
    ok = dest.exists() and dest.stat().st_size == size
    record = dict(file=name, bytes=dest.stat().st_size if dest.exists() else 0, expected=size, ok=ok,
                  seconds=round(time.perf_counter() - started, 1))
    if ok:
        stamp = RAW / (name + ".sha256")
        digest = sha(dest)
        if stamp.exists():
            assert stamp.read_text().strip() == digest, f"{name} changed on Drive since its first download"
        else:
            stamp.write_text(digest + "\n")
        record["sha256"] = digest
    return record


def fetch_all():
    return [download(name) for name in FILES]


def extract_scan(scan):
    """Unpack one scan to local disk. Returns the folder that holds `splitted`."""
    root = LOCAL / ("scan_" + scan)
    frames = root / "splitted" / "radiometric"
    if not (frames.is_dir() and len(list(frames.glob("*.tiff"))) == FRAMES[scan]):
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True)
        with zipfile.ZipFile(RAW / SCANS[scan]) as z:
            z.extractall(root)
    count = len(list(frames.glob("*.tiff")))
    assert count == FRAMES[scan], f"scan {scan}: {count} frames, expected {FRAMES[scan]}"
    assert (root / "splitted" / "gps" / "gps.json").is_file() and (root / "splitted" / "timestamps.csv").is_file()
    return root


def scan_summary(scan):
    root = extract_scan(scan)
    gps = json.loads((root / "splitted" / "gps" / "gps.json").read_text())
    stamps = (root / "splitted" / "timestamps.csv").read_text().split()
    lon, lat = [g[0] for g in gps], [g[1] for g in gps]
    metres = 111_320.0
    east = metres * math.cos(math.radians(sum(lat) / len(lat)))
    return dict(scan=scan, frames=FRAMES[scan], gps_rows=len(gps), gps_fixes=len({tuple(g) for g in gps}),
                first=stamps[0], last=stamps[-1],
                east_west_m=round((max(lon) - min(lon)) * east, 1),
                north_south_m=round((max(lat) - min(lat)) * metres, 1))


# ----------------------------------------------------------------------------- container
def udocker(*args, timeout=None, check=True):
    env = dict(os.environ, UDOCKER_DIR=str(UDOCKER_DIR))
    result = subprocess.run(["udocker", "--allow-root", *args], capture_output=True, text=True,
                            timeout=timeout, env=env)
    if check and result.returncode != 0:
        raise RuntimeError(f"udocker {' '.join(args)} failed:\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}")
    return result


def gpu_on_host():
    if shutil.which("nvidia-smi") is None:
        return None
    r = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return r.stdout.strip()


def run_inside(command, env=None, binds=(), timeout=None):
    """Run a bash command inside the PV Hawk container. Returns (code, output)."""
    args = ["run", f"--workdir={INSIDE}"]
    args += [f"--env={k}={v}" for k, v in (env or {}).items()]
    args += [f"--volume={host}:{inside}" for host, inside in binds]
    try:
        r = udocker(*args, CONTAINER, "/bin/bash", "-c", command, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        out = error.stdout.decode() if isinstance(error.stdout, bytes) else (error.stdout or "")
        return 124, out + "\n[stopped at the time limit]"
    return r.returncode, r.stdout + r.stderr


def container_root():
    r = udocker("inspect", "-p", CONTAINER, check=False)
    path = r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else ""
    return Path(path) if path and Path(path).is_dir() else None


def manifest_digest():
    """SHA-256 of the image manifest that udocker stored, to compare with the Docker Hub digest."""
    repo, tag = IMAGE.split(":")
    found = sorted((UDOCKER_DIR / "repos" / repo / tag).glob("manifest*"))
    return ("sha256:" + sha(found[0])) if found else None


def source_tree():
    src = LOCAL / "pv-hawk-src"
    head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True)
    if head.returncode != 0 or head.stdout.strip() != SOURCE_COMMIT:
        shutil.rmtree(src, ignore_errors=True)
        subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", SOURCE_REPO, str(src)],
                       check=True)
        # The calibration images and the documentation (about 1 GB) are not needed.
        subprocess.run(["git", "-C", str(src), "sparse-checkout", "set", "--no-cone", "/*", "!/docs/",
                        "!/calibration/camera_8hz/images_calibration/", "!/calibration/camera_30hz/images_calibration/"],
                       check=True)
        subprocess.run(["git", "-C", str(src), "checkout", "--quiet", SOURCE_COMMIT], check=True)
    head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True)
    assert head.stdout.strip() == SOURCE_COMMIT
    return src


def copy_source(src, root):
    target = root / INSIDE.strip("/")
    opensfm = target / "extractor" / "mapping" / "OpenSfM"
    built = sorted(str(p.relative_to(opensfm)) for p in opensfm.rglob("*.so")) if opensfm.is_dir() else []
    assert built, "the image has no compiled OpenSfM under /pvextractor"

    def ignore(folder, names):
        rel = Path(folder).relative_to(src).as_posix()
        return [n for n in names if (n if rel == "." else f"{rel}/{n}") in SKIP]

    shutil.copytree(src, target, dirs_exist_ok=True, ignore=ignore)
    for name in WEIGHTS:
        shutil.copy2(RAW / name, target / MASK_RCNN.replace(INSIDE + "/", "") / name)
    return built


def prepare_container():
    """Install udocker, pull and create the container once per runtime, copy the source and weights."""
    if shutil.which("udocker") is None:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", f"udocker=={UDOCKER}"], check=True)
    UDOCKER_DIR.mkdir(parents=True, exist_ok=True)
    udocker("install", timeout=1800)
    version = udocker("version", check=False).stdout.strip().splitlines()
    started = time.perf_counter()
    root = container_root()
    if root is None:
        udocker("pull", IMAGE, timeout=3 * 3600)
        udocker("create", f"--name={CONTAINER}", IMAGE, timeout=3600)
        root = container_root()
    assert root is not None, "udocker created no container"
    built = copy_source(source_tree(), root)
    host_gpu = gpu_on_host()
    mode, gpu_ok = "P1", False
    if host_gpu:
        udocker("setup", "--nvidia", "--force", CONTAINER, timeout=1800)
        for mode in ("P1", "F3"):
            udocker("setup", f"--execmode={mode}", CONTAINER, timeout=1800)
            gpu_ok = gpu_inside()
            if gpu_ok:
                break
        else:
            mode = "P1"
            udocker("setup", "--execmode=P1", CONTAINER, timeout=1800)
    code, out = run_inside("python -c \"import sys, tensorflow as tf; print(sys.version.split()[0], tf.__version__)\"",
                           env={"CUDA_VISIBLE_DEVICES": "-1", "TF_CPP_MIN_LOG_LEVEL": "3"}, timeout=1800)
    # udocker adds its own banner lines to the output, so the version line is found by its shape.
    found = re.findall(r"^(\d+\.\d+\.\d+) (\d+\.\d+\.\d+)\s*$", out, re.M) if code == 0 else []
    versions = list(found[-1]) if found else ["?", "?"]
    return dict(udocker=version[:2], image=IMAGE, hub_digest=IMAGE_DIGEST, stored_manifest=manifest_digest(),
                source_commit=SOURCE_COMMIT, opensfm_built=built, host_gpu=host_gpu, exec_mode=mode,
                gpu_in_container=gpu_ok, python_in_image=versions[0],
                tensorflow_in_image=versions[1], setup_minutes=round((time.perf_counter() - started) / 60, 1),
                host_cpus=os.cpu_count(), host=platform.platform())


def gpu_inside():
    code, out = run_inside(
        "python -c \"import tensorflow as tf; print('GPU', tf.test.is_gpu_available(cuda_only=True))\"",
        env={"TF_CPP_MIN_LOG_LEVEL": "3"}, timeout=3600)
    return code == 0 and "GPU True" in out


# ----------------------------------------------------------------------------- PV Hawk tests
RESULT = re.compile(r"^(test\w+) \(([\w.]+)\)\s*\.\.\.\s*(ok|FAIL|ERROR|skipped.*|expected failure|unexpected success)\s*$")


def parse_unittest(text):
    """Per-test results and the summary of a verbose unittest run."""
    rows = []
    for line in text.splitlines():
        m = RESULT.match(line.strip())
        if m:
            rows.append(dict(test=f"{m.group(2)}.{m.group(1)}", result=m.group(3).split()[0]))
    seen = {r["test"] for r in rows}
    for kind, name, owner in re.findall(r"^(FAIL|ERROR): (\w+) \(([\w.]+)\)", text, re.M):
        if f"{owner}.{name}" not in seen:
            rows.append(dict(test=f"{owner}.{name}", result=kind))
            seen.add(f"{owner}.{name}")
    ran = re.findall(r"^Ran (\d+) tests? in ([\d.]+)s", text, re.M)
    final = re.findall(r"^(OK|FAILED)\b.*$", text, re.M)
    return dict(rows=rows, ran=int(ran[-1][0]) if ran else 0, seconds=float(ran[-1][1]) if ran else None,
                verdict=final[-1] if final else "none")


def run_pvhawk_tests():
    command = "python -m unittest -v tests/unit/test_*.py tests/integration/test_*.py 2>&1"
    started = time.perf_counter()
    code, out = run_inside(command, env={"CUDA_VISIBLE_DEVICES": "-1", "TF_CPP_MIN_LOG_LEVEL": "2"},
                           timeout=int(TEST_HOURS * 3600))
    parsed = parse_unittest(out)
    parsed.update(exit_code=code, minutes=round((time.perf_counter() - started) / 60, 1),
                  passed=code == 0 and parsed["verdict"] == "OK" and parsed["ran"] > 0
                  and not any(r["result"] in ("FAIL", "ERROR") for r in parsed["rows"]))
    return parsed, out


# ----------------------------------------------------------------------------- detector timing
TIMER = r'''
import sys, time, json, glob, os
sys.path.insert(0, "/pvextractor")
t0 = time.perf_counter()
from extractor.segmentation import inference
t1 = time.perf_counter()
out = sys.argv[2]
inference.run(sys.argv[1], out, "ir", gpu_count=1, images_per_gpu=8, detection_min_confidence=0.9,
              weights_file_ir="{w}/mask_rcnn_pv_modules_0120.h5", weights_file_rgb="{w}/mask_rcnn_pv_modules_rgb_0059.h5",
              output_video_fps=8.0)
t2 = time.perf_counter()
counts = {{os.path.basename(f)[:-4]: sum(1 for _ in open(f)) for f in sorted(glob.glob(os.path.join(out, "rois", "*.csv")))}}
print("TIMING " + json.dumps(dict(import_s=t1 - t0, run_s=t2 - t1, counts=counts)))
'''.format(w=MASK_RCNN)


def timing_inputs():
    scan = extract_scan("A") / "splitted"
    frames = sorted((scan / "radiometric").glob("*.tiff"))
    base = LOCAL / "timing"
    for n in TIMING_FRAMES:
        target = base / f"n{n}" / "splitted" / "radiometric"
        if not (target.is_dir() and len(list(target.glob("*.tiff"))) == n):
            shutil.rmtree(target.parent.parent, ignore_errors=True)
            target.mkdir(parents=True)
            for f in frames[:n]:
                shutil.copy2(f, target / f.name)
    (base / "timer.py").write_text(TIMER)
    return base


def time_detector(processors):
    base = timing_inputs()
    rows, counts = [], {}
    for processor in processors:
        env = {"TF_CPP_MIN_LOG_LEVEL": "2"}
        if processor == "cpu":
            env["CUDA_VISIBLE_DEVICES"] = "-1"
        for n in TIMING_FRAMES:
            out_dir = f"/timing/out_{processor}_{n}"
            code, out = run_inside(f"python /timing/timer.py /timing/n{n}/splitted {out_dir} 2>&1", env=env,
                                   binds=[(str(base), "/timing")], timeout=4 * 3600)
            line = [x for x in out.splitlines() if x.startswith("TIMING ")]
            if code != 0 or not line:
                rows.append(dict(processor=processor, frames=n, ok=False, run_s=None, detections=None,
                                 tail=out[-1500:]))
                break
            t = json.loads(line[-1][7:])
            counts[(processor, n)] = t["counts"]
            rows.append(dict(processor=processor, frames=n, ok=len(t["counts"]) == n, run_s=round(t["run_s"], 2),
                             detections=sum(t["counts"].values()), tail=""))
    return rows, counts


def projection(rows):
    """Seconds per frame from the two run lengths, and hours for both scans, per processor."""
    total = sum(FRAMES.values())
    out = []
    for processor in dict.fromkeys(r["processor"] for r in rows):
        mine = {r["frames"]: r for r in rows if r["processor"] == processor and r["ok"]}
        lo, hi = TIMING_FRAMES
        if lo in mine and hi in mine:
            per = (mine[hi]["run_s"] - mine[lo]["run_s"]) / (hi - lo)
            per = max(per, mine[hi]["run_s"] / hi / 10)  # guards a noisy short run
            out.append(dict(processor=processor, seconds_per_frame=round(per, 3),
                            startup_s=round(mine[lo]["run_s"] - lo * per, 1),
                            hours_both_scans=round(per * total / 3600, 2)))
        else:
            out.append(dict(processor=processor, seconds_per_frame=None, startup_s=None, hours_both_scans=None))
    return out


def agreement(counts):
    """Frames with the same number of detections on the GPU and the CPU, over the 100 timing frames."""
    n = TIMING_FRAMES[1]
    if ("gpu", n) not in counts or ("cpu", n) not in counts:
        return None
    g, c = counts[("gpu", n)], counts[("cpu", n)]
    same = sum(1 for k in c if g.get(k) == c[k])
    return dict(frames=len(c), same_count=same, gpu_detections=sum(g.values()), cpu_detections=sum(c.values()))


def decide(downloads, tests, projections):
    reasons = []
    if not all(d["ok"] for d in downloads):
        reasons.append("a release file did not download in full")
    if not tests.get("passed"):
        reasons.append("PV Hawk's own tests did not all pass in the container")
    hours = [p["hours_both_scans"] for p in projections if p["hours_both_scans"] is not None]
    best = min(hours) if hours else None
    if best is None:
        reasons.append("the detector did not complete the timing runs")
    elif best > LIMIT_HOURS:
        reasons.append(f"the projected detector time is {best:.1f} h, above {LIMIT_HOURS:.0f} h")
    return dict(go=not reasons, reasons=reasons, best_hours=best, limit_hours=LIMIT_HOURS)


# ----------------------------------------------------------------------------- release
def publish(downloads, scans, environment, tests, test_log, timing, projections, match, decision):
    REPORTS.mkdir(parents=True, exist_ok=True)
    files = {}

    def table(name, rows, fields):
        path = REPORTS / name
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        files[name] = path

    table("downloads.csv", downloads, ["file", "bytes", "expected", "ok", "sha256", "seconds"])
    table("scans.csv", scans, ["scan", "frames", "gps_rows", "gps_fixes", "first", "last", "east_west_m",
                               "north_south_m"])
    table("pvhawk_tests.csv", tests["rows"], ["test", "result"])
    table("timing.csv", timing, ["processor", "frames", "ok", "run_s", "detections"])
    table("projection.csv", projections, ["processor", "seconds_per_frame", "startup_s", "hours_both_scans"])
    tail = "\n".join(test_log.splitlines()[-200:]) + "\n"
    (REPORTS / "pvhawk_tests_tail.txt").write_text(tail)
    files["pvhawk_tests_tail.txt"] = REPORTS / "pvhawk_tests_tail.txt"
    summary_tests = {k: tests[k] for k in ("ran", "seconds", "verdict", "exit_code", "minutes", "passed")}
    write_json(REPORTS / "environment.json", environment)
    write_json(REPORTS / "decision.json", dict(decision, tests=summary_tests, gpu_cpu_agreement=match,
                                               protocol_sha256=sha(PROTOCOL)))
    files["environment.json"], files["decision.json"] = REPORTS / "environment.json", REPORTS / "decision.json"
    lines = ["# Real plant data and PV Hawk software (notebook 16)", "",
             f"Decision: **{'go' if decision['go'] else 'no-go'}**.", ""]
    lines += [f"- {r}" for r in decision["reasons"]] or ["- Every release file downloaded, every PV Hawk test passed, "
                                                        "and the detector fits the time limit."]
    lines += ["", "## Data", ""]
    lines += [f"- Scan {s['scan']}: {s['frames']} thermal frames, {s['first'][:19]} to {s['last'][11:19]}, about "
              f"{s['east_west_m']} m by {s['north_south_m']} m." for s in scans]
    lines += ["", "## PV Hawk tests", "",
              f"{tests['ran']} tests, verdict {tests['verdict']}, exit code {tests['exit_code']}, "
              f"{tests['minutes']} min on the CPU inside `{IMAGE}`."]
    lines += ["", "## Detector time", ""]
    lines += [f"- {p['processor'].upper()}: {p['seconds_per_frame']} s per frame, {p['hours_both_scans']} h for "
              f"both scans" for p in projections]
    if match:
        lines += [f"- Same detection count on GPU and CPU in {match['same_count']} of {match['frames']} frames."]
    lines += ["", f"Container: {environment['image']}, exec mode {environment['exec_mode']}, TensorFlow "
              f"{environment['tensorflow_in_image']}, GPU used inside: {environment['gpu_in_container']}."]
    (REPORTS / "summary.md").write_text("\n".join(lines) + "\n")
    files["summary.md"] = REPORTS / "summary.md"
    index = {name: sha(path) for name, path in sorted(files.items())}
    write_json(REPORTS / "checksums.json", dict(stage=STAGE, files=index))
    return index


def verify():
    idx = json.loads((REPORTS / "checksums.json").read_text())
    return {name: sha(REPORTS / name) for name in idx["files"]} == idx["files"]


def log_decision(decision):
    marker = "<!-- real-plant-16 -->"
    old = C.DESIGN_LOG.read_text()
    if marker not in old:
        verdict = "go" if decision["go"] else "no-go (" + "; ".join(decision["reasons"]) + ")"
        best = "n/a" if decision["best_hours"] is None else f"{decision['best_hours']:.1f} h"
        note = (f"## Real plant, data and software\n\n{marker}\n\n[Decision](../reports/16_real_plant/summary.md): "
                f"{verdict}. Two public thermal scans of the same twelve rows of a real solar plant (PV Hawk release "
                f"v1.0.0) and PV Hawk's own image, run through udocker; projected detector time for both scans "
                f"{best}, limit {LIMIT_HOURS:.0f} h.\n")
        C.DESIGN_LOG.write_text(old.rstrip() + "\n\n" + note)
    assert C.DESIGN_LOG.read_text().count(marker) == 1
