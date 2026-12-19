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
SUITE_VERSION = 0                        # notebook 00: layout only; notebook 01 ports the prototype core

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
