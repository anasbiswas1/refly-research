"""Layout and evidence checks for notebook 00."""
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config  # noqa: E402


def test_layout():
    for d in ("src", "tools", "tests", "reports", "docs", "notebooks", "archive"):
        assert (config.REPO_DIR / d).is_dir(), d
    assert (config.REPO_DIR / "tools" / "commit_cell.py").is_file()
    assert (config.DOCS / "plan_v2.md").is_file() and (config.DOCS / "design_log.md").is_file()


def test_dev_evidence_unchanged():
    manifest = json.loads((config.DEV_V2 / "manifest.json").read_text())
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256((config.DEV_V2 / name).read_bytes()).hexdigest() == digest, name


def test_dev_evidence_counts():
    d = pd.read_csv(config.DEV_V2 / "decisions.csv")
    assert len(d) == 56 and d["farm"].nunique() == config.DEV_FARMS
    counts = d["result"].value_counts().to_dict()
    assert counts == {"two flights": 23, "one flight": 13, "processing only": 8,
                       "more than two required": 8, "already valid": 3, "catalogue infeasible": 1}
    solved = d[d["mip_status"] == "optimal"]
    assert len(solved) == 47
    assert (solved["trips"] == solved["mip_trips"]).all() and (solved["final_cost"] == solved["mip_cost"]).all()
