"""Property tests: every instance is built around a known valid schedule, so it is feasible by
construction. The solver must return FEASIBLE and the jury validator must accept the result.
Run a different sample with:  PROP_SEED_OFFSET=100 python -m pytest tests/test_properties.py"""
import os

import pytest

from conftest import verdict
from generators import make_instance

OFFSET = int(os.environ.get("PROP_SEED_OFFSET", "0"))


@pytest.mark.parametrize("seed", [OFFSET + s for s in range(8)])
@pytest.mark.parametrize("n,legs", [(6, 1), (8, 1), (8, 2), (9, 1), (10, 1)])
def test_feasible_by_construction(solve_fn, seed, n, legs):
    raw = make_instance(seed, n, legs)
    res = solve_fn(raw, 6.0)
    assert res["status"] == "FEASIBLE", f"seed={seed} n={n} legs={legs}: {res}"
    rep = verdict(raw, res)
    assert rep["verdict"] == "PASS", f"seed={seed}: {rep['errors']}"
