"""PRO match scoring and soft schedule objectives."""
from __future__ import annotations

from itertools import combinations
import re

DEFAULT_ATTRACTIVENESS = {
    "weights": {
        "power_rating": 30,
        "attendance": 20,
        "tv_viewers": 20,
        "stadium_fill": 15,
        "attendance_trend": 15,
    },
    "derby_bonus": 10,
    "stakes_bonus": 10,
    "hit_threshold": 70,
    "hit_balance_weight": 1,
    "calm_rounds": 2,
    "calm_max_hits": 0,
    "stakes_rounds": 4,
    "wish_weight": 5,
    "showcase_weight": 5,
    "break_slack": 1,
}


def _average(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _attendance(team: dict) -> float | None:
    current = team.get("attendance_2026_27_so_far")
    if isinstance(current, (int, float)):
        return float(current)
    history = team.get("attendance", {})
    return _average([float(value) for value in history.values() if isinstance(value, (int, float))])


def _attendance_slope(team: dict) -> float | None:
    history = team.get("attendance", {})
    points = [
        (int(match.group(1)), float(value))
        for season, value in history.items()
        if (match := re.match(r"^(\d{4})", str(season)))
        if isinstance(value, (int, float))
    ]
    if len(points) < 2:
        return None
    mean_x = sum(x for x, _ in points) / len(points)
    mean_y = sum(y for _, y in points) / len(points)
    denominator = sum((x - mean_x) ** 2 for x, _ in points)
    if not denominator:
        return None
    return sum((x - mean_x) * (y - mean_y) for x, y in points) / denominator


def _normalized(value: float | None, maximum: float | None) -> float:
    if value is None:
        return 50.0
    if maximum is None or maximum <= 0:
        return 50.0
    return max(0.0, min(100.0, 100.0 * value / maximum))


def prepare_pro_objectives(data: dict) -> dict:
    """Build normalized pair scores and merge the optional objective configuration."""
    supplied_config = data.get("attractiveness", {})
    config = {**DEFAULT_ATTRACTIVENESS, **supplied_config}
    if "calm_rounds" not in supplied_config and len(data.get("teams", [])) != 18:
        config["calm_rounds"] = 0
    config["weights"] = {
        **DEFAULT_ATTRACTIVENESS["weights"],
        **supplied_config.get("weights", {}),
    }

    teams = {team["name"]: team for team in data.get("teams", [])}
    attendance = {name: _attendance(team) for name, team in teams.items()}
    attendance_max = max((value for value in attendance.values() if value is not None), default=None)
    viewers = {
        name: float(team["tv_viewers"]) if isinstance(team.get("tv_viewers"), (int, float)) else None
        for name, team in teams.items()
    }
    viewers_max = max((value for value in viewers.values() if value is not None), default=None)
    slopes = {name: _attendance_slope(team) for name, team in teams.items()}

    derbies = {frozenset(pair) for pair in data.get("derbies", [])}
    scores: dict[tuple[str, str], int] = {}
    weights = config["weights"]
    weight_total = sum(weights.values())
    if weight_total <= 0:
        raise ValueError("Atrakcyjność musi mieć co najmniej jedną dodatnią wagę.")
    for left_name, right_name in combinations(teams, 2):
        left, right = teams[left_name], teams[right_name]
        rating = _average([
            float(left["power_rating"]) if isinstance(left.get("power_rating"), (int, float)) else 50.0,
            float(right["power_rating"]) if isinstance(right.get("power_rating"), (int, float)) else 50.0,
        ])
        pair_slope = _average([
            slope for slope in (slopes[left_name], slopes[right_name]) if slope is not None
        ])
        for home_name, away_name in ((left_name, right_name), (right_name, left_name)):
            home = teams[home_name]
            features = {
                "power_rating": rating,
                "attendance": _normalized(attendance[home_name], attendance_max),
                "tv_viewers": _normalized(_average([
                    value for value in (viewers[left_name], viewers[right_name]) if value is not None
                ]), viewers_max),
                "stadium_fill": float(home.get("stadium_fill", 0.5)) * 100
                if isinstance(home.get("stadium_fill", 0.5), (int, float)) else 50.0,
                "attendance_trend": max(0.0, min(100.0, 50.0 + (pair_slope or 0.0) / 100.0)),
            }
            base_score = sum(features[key] * weight for key, weight in weights.items()) / weight_total
            derby = frozenset((left_name, right_name)) in derbies
            championship = left.get("championship_fight") is True and right.get("championship_fight") is True
            relegation = left.get("relegation_fight") is True and right.get("relegation_fight") is True
            bonus = (config["derby_bonus"] if derby else 0) + (
                config["stakes_bonus"] if championship or relegation else 0
            )
            scores[(home_name, away_name)] = round(max(0.0, min(100.0, base_score + bonus)) * 10)

    return {"config": config, "scores": scores, "teams": list(teams.values())}


def add_calm_round_constraints(model, prepared: dict) -> tuple[list, list]:
    """Constrain early hit counts; used in both PRO solving phases."""
    inst = model.inst
    config = prepared["config"]
    pair_scores = {}
    for (home, away), score in prepared["scores"].items():
        if home not in model.idx or away not in model.idx:
            continue
        pair = tuple(sorted((model.idx[home], model.idx[away])))
        pair_scores[pair] = max(score, pair_scores.get(pair, 0))
    threshold = round(float(config["hit_threshold"]) * 10)
    hit_pairs = [pair for pair, score in pair_scores.items() if score > threshold]
    round_hits = [
        sum(model.meet_lit(left, right, round_index) for left, right in hit_pairs)
        for round_index in range(inst.L)
    ]
    calm_rounds = min(int(config["calm_rounds"]), inst.L)
    showcase_rounds = set(inst.showcase_rounds)
    for round_index in range(calm_rounds):
        if round_index + 1 not in showcase_rounds:
            model.m.Add(round_hits[round_index] <= int(config["calm_max_hits"]))
    return round_hits, hit_pairs


def add_schedule_objective(model, prepared: dict, break_limit: int | None = None) -> None:
    """Balance hits and reward high-stakes fixtures in the final rounds of each season."""
    inst = model.inst
    config = prepared["config"]
    scores = prepared["scores"]
    if break_limit is not None:
        model.m.Add(sum(model.brk.values()) <= break_limit)

    pair_scores = {}
    for (home, away), score in scores.items():
        if home not in model.idx or away not in model.idx:
            continue
        pair = tuple(sorted((model.idx[home], model.idx[away])))
        pair_scores[pair] = max(score, pair_scores.get(pair, 0))
    round_hits, hit_pairs = add_calm_round_constraints(model, prepared)
    total_hits = len(hit_pairs)
    calm_rounds = min(int(config["calm_rounds"]), inst.L)

    deviations = []
    for round_index in range(calm_rounds, inst.L):
        count = round_hits[round_index]
        deviation = model.m.NewIntVar(0, inst.L * max(1, total_hits), f"hit_deviation_{round_index}")
        model.m.AddAbsEquality(deviation, (inst.L - calm_rounds) * count - total_hits)
        deviations.append(deviation)

    objective = -int(config["hit_balance_weight"]) * sum(deviations)
    stakes_rounds = min(int(config["stakes_rounds"]), inst.L)
    for (left, right), _score in pair_scores.items():
        left_name, right_name = inst.teams[left], inst.teams[right]
        left_data = next((team for team in prepared["teams"] if team["name"] == left_name), {})
        right_data = next((team for team in prepared["teams"] if team["name"] == right_name), {})
        is_stakes_match = (
            left_data.get("championship_fight") is True and right_data.get("championship_fight") is True
        ) or (
            left_data.get("relegation_fight") is True and right_data.get("relegation_fight") is True
        )
        if is_stakes_match:
            for round_index in range(max(0, inst.L - stakes_rounds), inst.L):
                objective += int(config["stakes_bonus"]) * model.meet_lit(left, right, round_index)

    for wish in inst.home_wishes:
        team = model.idx[wish["team"]]
        objective += int(config["wish_weight"]) * model.full_home(team, wish["round"] - 1)

    for round_number in inst.showcase_rounds:
        first_leg_round = round_number - inst.L if round_number > inst.L else round_number
        if 1 <= first_leg_round <= inst.L:
            objective += int(config["showcase_weight"]) * round_hits[first_leg_round - 1]

    model.m.Maximize(objective)
    model.obj_kind = "pro"


def attractiveness(prepared: dict, home: str, away: str) -> float:
    score = prepared["scores"].get((home, away), 500)
    return round(score / 10, 1)
