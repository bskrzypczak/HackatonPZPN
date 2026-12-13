"""Season-wide referee assignment for PRO schedules."""
from __future__ import annotations

from collections import defaultdict
from math import asin, ceil, cos, radians, sin, sqrt

from ortools.sat.python import cp_model

from .pro_objectives import attractiveness, prepare_pro_objectives


MIN_TEAM_REFEREE_GAP = 5
_EARTH_RADIUS_KM = 6371.0088


class RefereeAssignmentError(ValueError):
    """Raised when referees cannot be assigned under the supplied constraints."""


class RefereeAssignmentTimeout(RefereeAssignmentError):
    """Raised when no assignment is found within the solver time limit."""


def _distance_km(referee: dict, stadium: dict) -> int:
    lat1, lon1 = radians(referee["lat"]), radians(referee["lon"])
    lat2, lon2 = radians(stadium["lat"]), radians(stadium["lon"])
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    value = sin(delta_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    one_way = 2 * _EARTH_RADIUS_KM * asin(sqrt(min(1.0, value)))
    return round(2 * one_way)


def _city_key(value: str) -> str:
    return value.strip().casefold()


def _stakes_match(home: dict, away: dict) -> bool:
    return (
        home.get("championship_fight") is True and away.get("championship_fight") is True
    ) or (
        home.get("relegation_fight") is True and away.get("relegation_fight") is True
    )


def assign_referees(
    result: dict,
    teams_data: dict | None,
    referees_data: dict,
    *,
    time_limit: float = 5.0,
) -> dict:
    """Assign one eligible referee per match, prioritizing important matches and then distance."""
    if result.get("status") != "FEASIBLE":
        return result

    matches = result.get("matches", [])
    if not matches:
        return result
    if not teams_data:
        raise RefereeAssignmentError("Przydział sędziów wymaga danych klubów z --teams.")

    referees = referees_data.get("referees", [])
    if not referees:
        raise RefereeAssignmentError("Plik --referees nie zawiera żadnego sędziego.")
    rest_window = int(referees_data.get("referee_rest_window", 4))
    max_in_window = int(referees_data.get("referee_max_in_window", 3))
    if rest_window < 1 or max_in_window < 1 or max_in_window > rest_window:
        raise RefereeAssignmentError(
            "Limity odpoczynku sędziów są nieprawidłowe: referee_max_in_window "
            "musi być z zakresu 1–referee_rest_window."
        )
    default_max_matches = ceil(1.3 * len(matches) / len(referees))
    max_matches_by_referee = [
        int(referee.get("max_matches", default_max_matches))
        for referee in referees
    ]
    if sum(max_matches_by_referee) < len(matches):
        distinct_limits = set(max_matches_by_referee)
        if len(distinct_limits) == 1:
            limit = next(iter(distinct_limits))
            raise RefereeAssignmentError(
                f"Za mało sędziów przy limicie {limit} meczów na sezon."
            )
        raise RefereeAssignmentError(
            "Za mało sędziów przy podanych limitach meczów na sezon "
            f"(łączna liczba dostępnych miejsc: {sum(max_matches_by_referee)})."
        )

    teams = {team["name"]: team for team in teams_data.get("teams", [])}
    unavailable_dates = any(referee.get("unavailable") for referee in referees)
    if unavailable_dates and any(not match.get("date") for match in matches):
        raise RefereeAssignmentError(
            "Sprawdzenie niedostępności sędziów wymaga dat meczów; podaj poprawny --calendar."
        )

    for match in matches:
        for name in (match["home"], match["away"]):
            if name not in teams:
                raise RefereeAssignmentError(
                    f"Brak danych miasta drużyny {name!r} w pliku --teams."
                )
        if not all(
            isinstance(teams[match["home"]].get(field), (int, float))
            for field in ("lat", "lon")
        ):
            raise RefereeAssignmentError(
                f"Brak współrzędnych stadionu drużyny {match['home']!r} w pliku --teams."
            )

    prepared = prepare_pro_objectives(teams_data)
    model = cp_model.CpModel()
    assignment = {}
    candidates_by_match: dict[int, list[int]] = defaultdict(list)
    referees_by_round: dict[tuple[int, int], list] = defaultdict(list)
    assignments_by_referee: dict[int, list] = defaultdict(list)
    distance_by_assignment = {}
    quality_by_assignment = {}

    for match_index, match in enumerate(matches):
        home, away = teams[match["home"]], teams[match["away"]]
        home_city, away_city = _city_key(home["city"]), _city_key(away["city"])
        match_attractiveness = match.get("attractiveness")
        if match_attractiveness is None:
            match_attractiveness = attractiveness(prepared, match["home"], match["away"])
        importance = 100 + round(float(match_attractiveness))
        if _stakes_match(home, away):
            importance += 100

        for referee_index, referee in enumerate(referees):
            if _city_key(referee["city"]) in {home_city, away_city}:
                continue
            if match.get("date") in referee.get("unavailable", []):
                continue
            variable = model.NewBoolVar(f"referee_{match_index}_{referee_index}")
            assignment[(match_index, referee_index)] = variable
            candidates_by_match[match_index].append(referee_index)
            referees_by_round[(match["round"], referee_index)].append(variable)
            assignments_by_referee[referee_index].append(variable)
            distance_by_assignment[(match_index, referee_index)] = _distance_km(
                referee, home
            )
            quality_by_assignment[(match_index, referee_index)] = (
                round(float(referee["rating"]) * 100) * importance
            )

        if not candidates_by_match[match_index]:
            raise RefereeAssignmentError(
                f"Brak dostępnego sędziego dla meczu {match['home']} – {match['away']} "
                f"w kolejce {match['round']} (miasto lub niedostępność)."
            )
        model.Add(
            sum(assignment[(match_index, referee_index)]
                for referee_index in candidates_by_match[match_index]) == 1
        )

    for variables in referees_by_round.values():
        model.AddAtMostOne(variables)

    for referee_index, limit in enumerate(max_matches_by_referee):
        model.Add(sum(assignments_by_referee[referee_index]) <= limit)

    last_round = max(match["round"] for match in matches)
    for referee_index in range(len(referees)):
        for first_round in range(1, last_round - rest_window + 2):
            in_window = [
                assignment[(match_index, referee_index)]
                for match_index, match in enumerate(matches)
                if first_round <= match["round"] < first_round + rest_window
                and (match_index, referee_index) in assignment
            ]
            if in_window:
                model.Add(sum(in_window) <= max_in_window)

    for first_index, first_match in enumerate(matches):
        first_teams = {first_match["home"], first_match["away"]}
        for second_index in range(first_index + 1, len(matches)):
            second_match = matches[second_index]
            if (
                first_teams.intersection((second_match["home"], second_match["away"]))
                and abs(first_match["round"] - second_match["round"]) < MIN_TEAM_REFEREE_GAP
            ):
                for referee_index in range(len(referees)):
                    first = assignment.get((first_index, referee_index))
                    second = assignment.get((second_index, referee_index))
                    if first is not None and second is not None:
                        model.AddAtMostOne(first, second)

    max_total_distance = sum(
        max(distance_by_assignment[(match_index, referee_index)]
            for referee_index in candidates)
        for match_index, candidates in candidates_by_match.items()
    )
    distance_multiplier = max_total_distance + 1
    model.Maximize(sum(
        (
            distance_multiplier * quality_by_assignment[(match_index, referee_index)]
            - distance_by_assignment[(match_index, referee_index)]
        ) * variable
        for (match_index, referee_index), variable in assignment.items()
    ))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(0.1, time_limit)
    solver.parameters.num_search_workers = 2
    status = solver.Solve(model)
    if status == cp_model.INFEASIBLE:
        raise RefereeAssignmentError(
            "Nie można obsadzić wszystkich meczów sędziami przy zachowaniu "
            "ograniczeń miasta, dostępności i rotacji."
        )
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RefereeAssignmentTimeout(
            "Nie znaleziono przydziału sędziów w dostępnym limicie czasu."
        )

    for (match_index, referee_index), variable in assignment.items():
        if solver.Value(variable):
            matches[match_index]["referee"] = referees[referee_index]["id"]
    return result
