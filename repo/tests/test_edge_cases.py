"""Edge cases: invalid input, tiny leagues, deadlines."""
import json

from conftest import base, solve, verdict


def test_odd_teams_without_allow_byes_is_invalid_input(solve_fn):
    res = solve_fn(base(7))
    assert res["status"] == "INVALID_INPUT" and "H1" in res["reason"]


def test_two_teams(solve_fn):
    raw = base(2)
    res = solve_fn(raw)
    assert res["status"] == "FEASIBLE" and len(res["matches"]) == 1


def test_four_teams_two_legs(solve_fn):
    raw = base(4, legs=2)
    res = solve_fn(raw)
    assert verdict(raw, res)["verdict"] == "PASS"
    assert len(res["matches"]) == 12


def test_unknown_fields_are_ignored(solve_fn):
    raw = base(8, future_field={"x": 1}, scored=["K999"])
    assert solve_fn(raw)["status"] == "FEASIBLE"


def test_output_is_always_complete_json_even_with_a_tiny_budget(tmp_path):
    raw = base(16, scored=["L5"])
    res = solve(raw, tmp_path, budget=0.6)
    assert res["status"] in {"FEASIBLE", "UNKNOWN"}  # never a partial file, never a false INFEASIBLE
    json.dumps(res)


def test_tv_pick_with_same_team_twice_in_round_is_infeasible(solve_fn):
    raw = base(6, tv_picks=[{"id": "A", "round": 2, "teams": ["Legia", "Polonia"]},
                            {"id": "B", "round": 2, "teams": ["Legia", "Wisla"]}])
    assert solve_fn(raw)["status"] == "INFEASIBLE_PROVEN"
