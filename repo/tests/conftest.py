"""Shared helpers: run the solver in-process and check the result with the jury validator."""
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scheduler import clock  # noqa: E402,F401
from scheduler.cli import run  # noqa: E402
from validator.core import validate  # noqa: E402


def solve(raw: dict, tmp_path, budget: float = 6.0) -> dict:
    """Runs the solver on a raw instance; the budget is counted from NOW (not from process start)."""
    clock.T0 = time.time()
    out = tmp_path / "result.json"
    if out.exists():
        out.unlink()
    run(raw, str(out), budget)
    return json.loads(out.read_text(encoding="utf-8"))


def verdict(raw: dict, result: dict, expected: dict | None = None) -> dict:
    return validate(raw, result, expected)


@pytest.fixture
def solve_fn(tmp_path):
    return lambda raw, budget=6.0: solve(raw, tmp_path, budget)


def teams(n):
    names = ["Legia", "Polonia", "Wisla", "Lech", "Rakow", "Jagiellonia", "Pogon", "Gornik", "Slask", "Cracovia",
             "Zaglebie", "Korona", "Piast", "Ruch", "Stal", "Motor"]
    return names[:n]


def base(n=8, legs=1, **extra):
    d = {"schema_version": "1.0", "teams": teams(n), "legs": legs}
    d.update(extra)
    return d
