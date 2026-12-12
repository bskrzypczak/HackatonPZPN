"""Integration on the jury's public tests (slow): python -m pytest -m slow"""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "public_tests"
INDEX = json.loads((PUB / "index.json").read_text(encoding="utf-8"))


@pytest.mark.slow
@pytest.mark.parametrize("t", INDEX, ids=[t["test"] for t in INDEX])
def test_public_test_passes_within_limit(t, tmp_path):
    from validator.core import validate

    raw = json.loads((PUB / t["input"]).read_text(encoding="utf-8"))
    expected = json.loads((PUB / t["expected"]).read_text(encoding="utf-8"))
    out = tmp_path / "r.json"
    # limits from the card: 10 s for 8 teams, 20 s for K3/K4/K23, 60 s for the other 16-team tests
    limit = 8 if t["teams"] <= 8 else (17 if t["condition"] in ("K3", "K4", "K23") else 50)
    t0 = time.time()
    subprocess.run([sys.executable, str(ROOT / "solve.py"), "--basic", "--input", str(PUB / t["input"]), "--output", str(out)],
                   check=True, timeout=limit + 8)
    wall = time.time() - t0
    rep = validate(raw, json.loads(out.read_text(encoding="utf-8")), expected)
    assert rep["verdict"] == "PASS", rep["errors"]
    assert wall < limit + 3, f"too slow: {wall:.1f}s"  # performance regression guard
    base_breaks = (t.get("breaks_baseline"))
    if base_breaks and rep["breaks"] is not None and t["condition"] in ("K3", "K5", "L5"):
        assert rep["breaks"] < base_breaks  # must beat the jury's simple reference program
