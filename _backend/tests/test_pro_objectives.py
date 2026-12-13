import json
import time

from ortools.sat.python import cp_model

from scheduler import clock
from scheduler.cli import run
from scheduler.instance import parse
from scheduler.model import Model
from scheduler.pro_objectives import prepare_pro_objectives


def _team(name, *, rating=50, attendance=1000, fill=0.5, tv=1000, **extra):
    return {
        "name": name,
        "power_rating": rating,
        "attendance_2026_27_so_far": attendance,
        "stadium_fill": fill,
        "tv_viewers": tv,
        "attendance": {"2016/17": 800, "2017/18": 900, "2018/19": 1000},
        **extra,
    }


def test_attractiveness_is_directional_and_applies_derby_bonus():
    data = {
        "teams": [
            _team("A", fill=0.5),
            _team("B", fill=0.9),
        ],
        "derbies": [["A", "B"]],
        "attractiveness": {
            "weights": {
                "power_rating": 0,
                "attendance": 0,
                "tv_viewers": 0,
                "stadium_fill": 100,
                "attendance_trend": 0,
            },
            "derby_bonus": 5,
        },
    }

    scores = prepare_pro_objectives(data)["scores"]

    assert scores[("A", "B")] == 55 * 10
    assert scores[("B", "A")] == 95 * 10


def test_pro_solver_emits_scores_balances_hits_and_honors_stage_two_wishes(tmp_path):
    names = ["A", "B", "C", "D", "E", "F"]
    teams = [_team(name, championship_fight=name in {"A", "B"}) for name in names]
    teams_data = {
        "teams": teams,
        "derbies": [["A", "B"], ["C", "D"]],
        "shared_stadiums": [["A", "B"]],
        "wishes": [{"team": "A", "type": "away_only", "from": "2026-07-24",
                    "to": "2026-07-24", "reason": "remont"}],
        "attractiveness": {"hit_threshold": 80, "derby_bonus": 30, "break_slack": 1},
    }
    calendar = {
        "season": {"name": "2026/27", "start": "2026-07-24", "end": "2026-09-30", "rounds": 10},
        "midweek_allowed": False,
        "blocked": [],
        "national_team_windows": [],
        "european_dates": [],
        "public_holidays": [],
        "local_events": [
            {"date": "2026-07-26", "team": "C", "wish": "home", "name": "wydarzenie stadionowe"},
        ],
    }
    raw = {"teams": names}
    out = tmp_path / "pro.json"
    clock.T0 = time.time()
    run(raw, str(out), budget=5, mode="pro", teams_data=teams_data, calendar_data=calendar)
    result = json.loads(out.read_text(encoding="utf-8"))

    assert result["status"] == "FEASIBLE", result
    assert all(0 <= match["attractiveness"] <= 100 for match in result["matches"])
    hosts_by_round = {
        round_number: {match["home"] for match in result["matches"] if match["round"] == round_number}
        for round_number in range(1, 11)
    }
    assert "A" not in hosts_by_round[1]
    assert all(not {"A", "B"} <= hosts for hosts in hosts_by_round.values())
    assert "C" in hosts_by_round[1]
    ab_first_leg_round = next(
        match["round"] for match in result["matches"]
        if match["round"] <= 5 and {match["home"], match["away"]} == {"A", "B"}
    )
    assert ab_first_leg_round >= 2

    first_leg_hits = []
    for round_number in range(1, 6):
        hits = sum(
            match["attractiveness"] > 80
            for match in result["matches"]
            if match["round"] == round_number
        )
        first_leg_hits.append(hits)
    assert max(first_leg_hits) - min(first_leg_hits) <= 1


def test_pro_objective_preserves_break_bound():
    data = {"teams": [_team("A"), _team("B"), _team("C"), _team("D")]}
    model = Model(parse({
        "teams": ["A", "B", "C", "D"],
        "legs": 2,
        "pro_showcase_rounds": [5],
    }), objective="pro",
                  pro_data=data, break_limit=4)

    assert model.obj_kind == "pro"
    assert model.pro_prepared["config"]["break_slack"] == 1


def test_calm_rounds_exclude_showcase_and_allow_disabling():
    names = ["A", "B", "C", "D"]
    teams = [_team(name, rating=90 if name in {"A", "B"} else 10) for name in names]
    data = {
        "teams": teams,
        "attractiveness": {
            "weights": {
                "power_rating": 100,
                "attendance": 0,
                "tv_viewers": 0,
                "stadium_fill": 0,
                "attendance_trend": 0,
            },
            "hit_threshold": 70,
            "calm_rounds": 2,
            "calm_max_hits": 0,
        },
    }

    inst = parse({"teams": names, "legs": 2, "pro_showcase_rounds": [1]})
    model = Model(inst, objective="pro", pro_data=data)
    model.m.Add(model.meet_lit(0, 1, 0) == 1)
    solver = cp_model.CpSolver()
    assert solver.Solve(model.m) in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    matches = model.matches_from(key for key, var in model.x.items() if solver.Value(var))
    hit_rounds = {
        match["round"]
        for match in matches
        if match["attractiveness"] > model.pro_prepared["config"]["hit_threshold"]
    }
    assert 1 in hit_rounds
    assert 2 not in hit_rounds

    data["attractiveness"]["calm_rounds"] = 0
    no_calm_model = Model(parse({"teams": names, "legs": 2}), objective="pro", pro_data=data)
    no_calm_model.m.Add(no_calm_model.meet_lit(0, 1, 1) == 1)
    no_calm_solver = cp_model.CpSolver()
    assert no_calm_solver.Solve(no_calm_model.m) in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    assert no_calm_model.pro_prepared["config"]["calm_rounds"] == 0


def test_calm_round_default_preserves_legacy_small_leagues():
    prepared = prepare_pro_objectives({"teams": [_team(name) for name in "ABCD"]})

    assert prepared["config"]["calm_rounds"] == 0
