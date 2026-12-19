"""Central config. Import paths, constants and seed namespaces from here; never hardcode them in notebooks."""
import os
from pathlib import Path

PROJECT = "REFLY"
REPO_NAME = "refly-research"
GH_USER = "anasbiswas1"

DRIVE_ROOT = Path(os.environ.get("REFLY_DRIVE_ROOT", "/content/drive/MyDrive/REFLY_Research"))
REPO_DIR = Path(os.environ.get("REFLY_REPO_ROOT", str(DRIVE_ROOT / REPO_NAME)))
SECRETS = DRIVE_ROOT / ".secrets"

NOTEBOOKS = REPO_DIR / "notebooks"
SRC = REPO_DIR / "src"
REPORTS = REPO_DIR / "reports"
FIGURES = REPO_DIR / "figures"
DOCS = REPO_DIR / "docs"
ARCHIVE = REPO_DIR / "archive"
TESTS = REPO_DIR / "tests"
DATA = REPO_DIR / "data"                 # gitignored: large run stores
DEV_V2 = REPORTS / "dev_v2"              # v2 development evidence, unchanged
GO_NO_GO = REPORTS / "go_no_go"          # go/no-go results, unchanged

# ---------------------------------------------------------------- versions
SUITE_VERSION = 1                        # frozen port with development comparisons

# ---------------------------------------------------------------- study constants carried from plan v2
CAMERAS = ("A", "B", "C", "D")
SERVICES = ("P0", "P1", "P2")
PAIR_ANGLE_DEG = (20.0, 75.0)
MAX_NEW_FLIGHTS = 2
DISPATCH_FEES = (4.0, 20.0)
PROCESSING_FEES = (1.0, 2.0, 4.0)
DEV_FARMS = 8                            # development farms of the v2 evidence: decisions only, never confirmation
GO_NO_GO_CONFIG_HASH = "6223145cf59a162e"

# ---------------------------------------------------------------- seed namespaces (plan v2, section 12)
NS_TIMING = "refly2-time"
NS_TEST = "refly2-test"
NS_STRESS = "refly2-stress"

# Development settings and paths for the two notebook stages.
NS_DEV = "refly-v2-calibration-only"
NS_DEV_FEES = "fees-v2"
DEV_SIZE = 64
DEV_GRID = {DEV_SIZE: (4, 16)}
DEV_BANDS = (False, True)
COST_SCALE = 100
DEV_DISPATCH = int(DISPATCH_FEES[1])
DEV_PRICES = tuple(round(COST_SCALE * p) for p in PROCESSING_FEES)
DEV_LOSSES = tuple(range(1, 1 + len(CAMERAS) + len(SERVICES)))
DEV_SURVEY_BLOCKS = 32
PRICE_CAP = 32
PRICE_FOLLOWUP = 4096
DEFAULT_NODE_CAP = 200
EXCHANGE_ROUNDS = 2
EXCHANGE_DEPTH = 2
REFERENCE_SECONDS = 8
EXTENDED_SECONDS = 30
TINY_COUNT = 128
TINY_EXPECTED = ((83, 45), (115, 13))
V2_MANIFEST = DEV_V2 / "manifest.json"
V2_RECORDS = DEV_V2 / "development.json"
V2_NOTEBOOK = ARCHIVE / "REFLY_v2_Colab.ipynb"
CORE = ("config", "scene", "compile", "verify", "repair", "exchange", "agent", "milp")
PORT_CACHE = DATA / "01_port_core"
BASE_CACHE = DATA / "02_dev_baselines"
PORT_REPORT = REPORTS / "01_reproduction.csv"
DESIGN_LOG = DOCS / "design_log.md"
V3_PLAN = DOCS / "plan_v3.md"
PILOT_PLAN = DOCS / "timing_pilot.md"
POLICIES = {"a": "Proposed", "b": "No historic reprocessing",
            "c": "Reassign-and-refly", "d": "Trip-aware greedy"}
CAUSES = ("camera", "service")
TABLES = {k: REPORTS / ("02_" + k + ".csv") for k in
          ("decisions", "counts", "savings", "greedy", "farms", "extensions", "extended_savings", "mechanism")}
PORT_TEST = "test_port.py"
BASE_TEST = "test_baselines.py"
NS_TIMING_V3 = "refly3-time"
NS_TEST_V3 = "refly3-test"
NS_STRESS_V3 = "refly3-stress"

# Keep the original geometry and hash stable.
import hashlib, json
CFG = dict(
    version='go-no-go-v1',
    sizes=[50, 100, 200, 300],
    grid={50: (5, 10), 100: (10, 10), 200: (10, 20), 300: (15, 20)},
    test_grid={2: (1, 2), 8: (2, 4), 9: (1, 9)},
    concentration=['balanced', 'concentrated'],
    retention=[0.25, 0.75],
    maps_per_cell=3,
    variation_sizes=[50, 100],
    variation_maps_per_cell=2,
    panel=dict(dx=2.2, dy=6.0, z=1.2, tilt=25.0, half=0.5, jitter=0.2, rotate=10.0),
    camera=dict(fov=60.0, max_range=16.0, max_incidence=65.0),
    pair_angle=PAIR_ANGLE_DEG,
    historic=dict(spacing=12.0, alt=(11.0, 13.0), off_nadir=(0.0, 30.0), share=(0.5, 0.8), jitter=2.0),
    trips=dict(block=(2, 4), shots=3, alt=(8.0, 10.0), back=(4.0, 6.0), lateral=3.0, jitter=0.7),
    band_trips=dict(lengths=(2, 4), shots_per_block=2, lateral=2.5),
    cost=dict(dispatch=DISPATCH_FEES[0], per_m=0.5, per_shot=1.0, fees=PROCESSING_FEES, variation_dispatch=DISPATCH_FEES[1]),
    concentrated_share=0.8,
    cameras=CAMERAS,
    services=SERVICES,
    milp_seconds=120.0,
    variation_milp_seconds=180.0,
    lazy_seconds=60.0,
    lazy_sizes=[300],
    rule=dict(min_gap=0.05, decision_sizes=(200, 300), growth_from=50, growth_to=300, variation_size=100),
)
CFG_HASH = hashlib.sha256(json.dumps(CFG, sort_keys=True, default=str).encode()).hexdigest()[:16]
assert CFG_HASH == GO_NO_GO_CONFIG_HASH

# Fixed input records for dev_map. The recovery study never draws test farms here.
LEGACY_TABLE = '''key,panels,concentration,retention,seed,best_cost,best_bound,trip_cost,trip_count
variation_N50_balanced_R25_m0,50,balanced,0.25,150886970114960,43108,43108,51654,10
variation_N50_balanced_R25_m1,50,balanced,0.25,151311454379290,74116,40842,50843,10
variation_N50_balanced_R75_m0,50,balanced,0.75,102084949445727,40479,38806,49745,10
variation_N50_balanced_R75_m1,50,balanced,0.75,251802118725225,39386,39386,42397,8
variation_N50_concentrated_R25_m0,50,concentrated,0.25,1022641630971,44077,44077,44238,8
variation_N50_concentrated_R25_m1,50,concentrated,0.25,93147494750198,51338,43310,58768,11
variation_N50_concentrated_R75_m0,50,concentrated,0.75,243813838426184,44417,41670,45834,8
variation_N50_concentrated_R75_m1,50,concentrated,0.75,175382884745187,44166,43284,46857,9
variation_N100_balanced_R25_m0,100,balanced,0.25,193115416576957,79533,78807,87627,13
variation_N100_balanced_R25_m1,100,balanced,0.25,249970541306939,86212,86212,107899,16
variation_N100_balanced_R75_m0,100,balanced,0.75,251752768689054,96012,80972,98611,16
variation_N100_balanced_R75_m1,100,balanced,0.75,90829246191096,140945,84017,96126,14
variation_N100_concentrated_R25_m0,100,concentrated,0.25,136371068114242,149529,83642,100684,16
variation_N100_concentrated_R25_m1,100,concentrated,0.25,221761544493816,75783,75783,88159,14
variation_N100_concentrated_R75_m0,100,concentrated,0.75,97445092311392,126234,76156,90887,14
variation_N100_concentrated_R75_m1,100,concentrated,0.75,137307784719808,113842,80539,95168,16
'''

# Notebook 03. Timing only. Do not change the v2 geometry or seed constants.
P3_METHODS = ("a", "b", "c", "d", "multi", "binary", "scan")
P3_REPEATS = ("a", "binary", "scan")
P3_LAYOUTS = {64:(4,16), 128:(8,16)}
P3_PER = 4
P3_FIRST = 3
P3_DEADLINES = (2,5,10,20,30)
P3_LIMIT = max(P3_DEADLINES)
P3_RATES = (.95,.90)
P3_TARGETS = dict(flights=.10,cost=5.,completion=.05,greedy=.05)
P3_DRAWS, P3_SEED, P3_MIN, P3_UNDEFINED = 10000,72931,144,.01
P3_TOL = 1e-6
P3_STREAMS = ("geometry","archive","retention","service","fees","blocks","bands","order","outcomes")
P3_THREADS = ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS")
P3_DATA = DATA / "03_timing"
P3_REPORTS = REPORTS / "03_timing"
P3_DECISIONS = DOCS / "03_timing"
P3_TEST = "test_timing.py"
P3_ENGINE = SRC / "pilot_engine.py"
P3_MODULES = CORE + ("baselines","pilot_scene","pilot_methods","pilot_engine")
P3_WARM = "refly3-fixture"

# Notebook 03b. Separate storage and seeds for the second timing pilot.
NS_TIMING_RETRY = "refly3-time-r2"
P3B_DATA = DATA / "03b_timing"
P3B_REPORTS = REPORTS / "03b_timing"
P3B_DECISIONS = DOCS / "03b_timing"
P3B_ENGINE = SRC / "retry_engine.py"
P3B_MODULES = P3_MODULES + ("retry_methods", "retry_engine")
P3B_TEST = "test_retry.py"
P3B_ANALYSIS_TEST = "test_retry_analysis.py"
P3B_PRICE_TRIALS = 256
P3B_PRICE_SEED = 11383
P3B_REGRESSION = ((18,"P2","b"), (24,"P1","a"), (25,"P1","a"),
                  (27,"P1","a"), (28,"P0","a"), (30,"P2","a"))

# Notebook 04. The prior config bytes above belong to the 03b measurement contract.
P4_PILOT_COMMIT = "72c6a4d2b3566b4158028128de59d464a823f377"
P4_PILOT_ID = "16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e"
P4_PREVIOUS_ID = "cbef97e8cc2350ad27155e5f02601dc684c1fef7fc67a89a7f25caff54234dbc"
P4_PILOT = P3B_REPORTS / P4_PILOT_ID
P4_CHECKSUM = "138c2eff718008613fc67ae26c538fd6d81440808ef247a806fbe3751ed11acd"
P4_REFERENCES = {
    V3_PLAN: "4e1b5d9d1da211903616bc949ce88c5705cf04dffa86784a5c9bae81bdc49e63",
    PILOT_PLAN: "c8f09b86ca144e0b599cbf9d434782d552e7f2f60263de61eb230a9acd3a2ea5"}
P4_CONFIG_BYTES = 7683
P4_DIR = REPORTS / "04_freeze"
P4_LOCK = P4_DIR / "freeze.json"
P4_ORDER = P4_DIR / "order.csv"
P4_GATES = P4_DIR / "pilot_gates.csv"
P4_PRECISION = P4_DIR / "pilot_precision.csv"
P4_PROTOCOL = DOCS / "freeze_04.md"
P4_TEST = "test_study_freeze.py"
P4_SOURCES = SERVICES + CAMERAS
P4_METHODS = P3_METHODS
P4_MODULES = P3B_MODULES + ("retry_regression", "retry_report", "study_design",
                           "study_analysis", "study_freeze")
P4_STRATA = tuple((n, r, a) for n in P3_LAYOUTS for r in CFG["retention"]
                  for a in CFG["concentration"])
P4_N, P4_SECONDS = 144, 2
P4_PER = P4_N // len(P4_STRATA)
P4_ORDER_KEY = "order"
P4_ALPHA = 0.025
P4_NULL = 0.0
P4_ROUND_TOL = 1e-8
P4_STRESS_N = 48
P4_STRESS_REPLICATES = 3
P4_TRIP_SUCCESS, P4_PROCESS_SUCCESS = 0.85, 0.90
P5_DATA = DATA / "05_confirmation"
P5_REPORTS = REPORTS / "05_confirmation"
P5_MANIFEST = P5_REPORTS / "manifest.json"
P5_ENGINE = SRC / "confirmation_engine.py"
P5_TEST = "test_confirmation.py"
