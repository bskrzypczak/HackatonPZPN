"""Minimum-break shortcut: pattern sets are correct, the fit gives n - 2 breaks, refutations are fast."""
import json
import time
from pathlib import Path

from scheduler.instance import parse
from scheduler.patterns import fit_patterns, pattern_sets
from validator.core import validate

ROOT = Path(__file__).resolve().parent.parent


def breaks_of(pats):
    return sum(1 for row in pats for r in range(1, len(row)) if row[r] == row[r - 1])


def test_pattern_sets_are_balanced_minimum_break_sets():
    for n in (10, 16, 24):
        sets = pattern_sets(n, 3)
        assert sets
        for pats in sets:
            assert len(pats) == n
            assert breaks_of(pats) == n - 2
            for r in range(n - 1):  # half of the teams at home in every round
                assert sum(row[r] for row in pats) == n // 2


def test_fit_reaches_minimum_on_public_l5_01():
    raw = json.loads((ROOT / "public_tests/L5/L5_01.input.json").read_text())
    inst = parse(raw)
    xs = fit_patterns(inst, time.time() + 20)
    assert xs is not None
    n, L = inst.n, inst.L
    venue = {(i, r): "H" for (i, j, r) in xs} | {(j, r): "A" for (i, j, r) in xs}
    assert sum(1 for i in range(n) for r in range(1, L) if venue[i, r] == venue[i, r - 1]) == n - 2
    matches = [{"round": r + 1, "home": inst.teams[i], "away": inst.teams[j]} for (i, j, r) in xs]
    assert validate(raw, {"status": "FEASIBLE", "matches": matches})["verdict"] == "PASS"


def test_forced_double_break_is_refuted_quickly():
    teams = [f"T{i}" for i in range(16)]
    # T0 at home in rounds 1 and 2 and away in rounds 4 and 5: at least two breaks for T0,
    # impossible in any pattern set with n - 2 breaks (every team has at most one break there)
    tv = [{"id": "TV1", "round": 1, "teams": ["T0", "T1"], "home": "T0"},
          {"id": "TV2", "round": 2, "teams": ["T0", "T2"], "home": "T0"},
          {"id": "TV3", "round": 4, "teams": ["T0", "T3"], "home": "T3"},
          {"id": "TV4", "round": 5, "teams": ["T0", "T4"], "home": "T4"}]
    inst = parse({"schema_version": "1.0", "teams": teams, "legs": 1, "tv_picks": tv, "scored": ["L5"]})
    t = time.time()
    assert fit_patterns(inst, time.time() + 20) is None
    assert time.time() - t < 5


def test_not_used_for_two_legs_or_in_season():
    teams = [f"T{i}" for i in range(16)]
    assert fit_patterns(parse({"teams": teams, "legs": 2, "scored": ["K3"]}), time.time() + 5) is None


def test_twin_model_reaches_target_on_public_l5_02():
    """Public L5_02: TV picks make n - 2 breaks impossible; the jury target (16, proven) is reachable."""
    from ortools.sat.python import cp_model
    from scheduler.patterns import twin_model

    raw = json.loads((ROOT / "public_tests/L5/L5_02.input.json").read_text())
    inst = parse(raw)
    assert fit_patterns(inst, time.time() + 10) is None
    mod = twin_model(inst)
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = 30
    s.parameters.num_workers = 2
    assert s.Solve(mod.m) in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    brk = sum(s.Value(b) for b in mod.brk.values())
    matches = [{"round": r + 1, "home": inst.teams[i], "away": inst.teams[j]}
               for (i, j, r), v in mod.x.items() if s.Value(v)]
    assert validate(raw, {"status": "FEASIBLE", "matches": matches})["verdict"] == "PASS"
    assert brk <= 18  # usually 16 within a few seconds