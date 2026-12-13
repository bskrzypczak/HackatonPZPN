"""Season-wide match-to-timeslot assignment for PRO schedules."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from ortools.sat.python import cp_model

from .pro_objectives import DEFAULT_ATTRACTIVENESS, attractiveness, prepare_pro_objectives


_DAY_INDEX = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
_DEFAULT_SLOTS = [
    {"day": "fri", "time": "18:00", "value": 1},
    {"day": "fri", "time": "20:30", "value": 2},
    {"day": "sat", "time": "14:45", "value": 2},
    {"day": "sat", "time": "17:30", "value": 3},
    {"day": "sat", "time": "20:15", "value": 3},
    {"day": "sun", "time": "14:45", "value": 2},
    {"day": "sun", "time": "17:30", "value": 3},
    {"day": "sun", "time": "20:15", "value": 3},
    {"day": "mon", "time": "19:00", "value": 1},
    {"day": "sat", "time": "12:15", "value": 1, "reserve": True},
]

DEFAULT_TIMESLOTS = {
    "slots": _DEFAULT_SLOTS,
    "winter_months": [11, 12, 1, 2, 3],
}


class TimeslotAssignmentError(ValueError):
    """Raised when a valid schedule cannot be assigned to the supplied slots."""


def _week_anchor(round_date: date) -> date:
    if round_date.weekday() in (4, 5, 6):
        return round_date - timedelta(days=(round_date.weekday() - 4) % 7)
    return round_date - timedelta(days=round_date.weekday())


def _slot_date(round_date: date, day: str) -> date:
    week_start = _week_anchor(round_date)
    weekday = _DAY_INDEX[day]
    if round_date.weekday() in (4, 5, 6) and weekday <= 3:
        weekday += 7
    return week_start + timedelta(days=weekday - (4 if round_date.weekday() in (4, 5, 6) else 0))


def _calendar_allows(calendar: dict, candidate: date) -> bool:
    season = calendar["season"]
    start = date.fromisoformat(season["start"])
    end = date.fromisoformat(season["end"])
    if not start <= candidate <= end:
        return False
    for field in ("blocked", "national_team_windows"):
        for period in calendar.get(field, []):
            if date.fromisoformat(period["from"]) <= candidate <= date.fromisoformat(period["to"]):
                return False
    return True


def _slot_date_for_match(match: dict, slot: dict, calendar: dict | None) -> date | None:
    if calendar is None or not match.get("date"):
        return None
    round_date = date.fromisoformat(match["date"])
    candidate = _slot_date(round_date, slot["day"])
    if round_date.weekday() not in (4, 5, 6) and candidate < round_date:
        return None
    if not _calendar_allows(calendar, candidate):
        return None
    return candidate


def _matches_teams(teams_data: dict | None) -> dict[str, dict]:
    return {team["name"]: team for team in (teams_data or {}).get("teams", [])}


def _city_key(value: str) -> str:
    return value.strip().casefold()


def _european_competition_codes(team: dict) -> set[str]:
    name = str(team.get("europe_competition", "")).casefold()
    if "konferenc" in name or "conference" in name or "uecl" in name:
        return {"UECL"}
    if "mistrz" in name or "champions" in name or "ucl" in name:
        return {"UCL"}
    if "europ" in name or "uel" in name:
        return {"UEL"}
    return set()


def _is_european_rest_violation(match_date: date, european_dates: list[date]) -> bool:
    return any(
        (fixture.weekday() == 3 and 0 <= (match_date - fixture).days < 2)
        or (fixture.weekday() in (1, 2) and 0 <= (fixture - match_date).days < 3)
        for fixture in european_dates
    )


def _foreign_match_collisions(match_date: date, match_time: str, foreign_matches: list[dict]) -> list[dict]:
    match_minutes = int(match_time[:2]) * 60 + int(match_time[3:])
    collisions = []
    for fixture in foreign_matches:
        if fixture.get("date") != match_date.isoformat():
            continue
        fixture_time = fixture.get("time")
        if not isinstance(fixture_time, str) or len(fixture_time) != 5:
            continue
        fixture_minutes = int(fixture_time[:2]) * 60 + int(fixture_time[3:])
        if abs(match_minutes - fixture_minutes) < 120:
            collisions.append(fixture)
    return collisions


def assign_match_slots(result: dict, teams_data, calendar, timeslots: dict, *, time_limit: float = 5.0) -> dict:
    """Przydział slotów; gdy wspólna godzina ostatnich kolejek jest niewykonalna, liczy bez niej i ostrzega."""
    try:
        return _assign_match_slots(result, teams_data, calendar, timeslots, time_limit=time_limit)
    except TimeslotAssignmentError as error:
        if not timeslots.get("final_rounds_simultaneous") or "limicie czasu" in str(error):
            raise
        relaxed = {**timeslots, "final_rounds_simultaneous": 0}
        result = _assign_match_slots(result, teams_data, calendar, relaxed, time_limit=time_limit)
        result.setdefault("warnings", []).append(
            "Nie udało się ustawić meczów o stawkę w ostatnich kolejkach o jednej godzinie "
            f"(np. przez odpoczynek po pucharach): {error}"
        )
        return result


def _assign_match_slots(
    result: dict,
    teams_data: dict | None,
    calendar: dict | None,
    timeslots: dict,
    *,
    time_limit: float = 5.0,
) -> dict:
    """Add date/day/time/slot fields by optimizing all fixtures together."""
    if result.get("status") != "FEASIBLE":
        return result

    matches = result.get("matches", [])
    slots = timeslots.get("slots", [])
    if not matches:
        return result

    matches_by_round: dict[int, list[int]] = defaultdict(list)
    for index, match in enumerate(matches):
        matches_by_round[match["round"]].append(index)
    for round_number, indices in matches_by_round.items():
        if len(slots) < len(indices):
            raise TimeslotAssignmentError(
                f"Za mało slotów: kolejka {round_number} ma {len(indices)} meczów, "
                f"a dostępnych slotów jest {len(slots)}."
            )

    team_data = _matches_teams(teams_data)
    prepared = prepare_pro_objectives(teams_data) if teams_data and teams_data.get("teams") else None
    euro_teams = {
        name for name, team in team_data.items() if team.get("plays_in_europe") is True
    }
    european_dates_by_team = {}
    all_european_dates = (calendar or {}).get("european_dates", [])
    for name in euro_teams:
        competitions = _european_competition_codes(team_data[name])
        selected_dates = [
            day
            for entry in all_european_dates
            if not competitions or entry.get("competition") in competitions
            for day in entry.get("dates", [])
        ]
        european_dates_by_team[name] = [date.fromisoformat(day) for day in selected_dates]
    avoided_holidays = {
        date.fromisoformat(item["date"])
        for item in (calendar or {}).get("public_holidays", [])
        if item.get("avoid", False)
    }
    no_home_events_by_date: dict[date, list[dict]] = defaultdict(list)
    for event in (calendar or {}).get("local_events", []):
        if event.get("wish") == "no_home" and event.get("city"):
            no_home_events_by_date[date.fromisoformat(event["date"])].append(event)
    foreign_matches_by_date: dict[date, list[dict]] = defaultdict(list)
    for fixture in (calendar or {}).get("foreign_matches", []):
        foreign_matches_by_date[date.fromisoformat(fixture["date"])].append(fixture)
    winter_months = set(timeslots.get("winter_months", []))
    # ostatnie kolejki: mecze drużyn walczących o mistrzostwo lub utrzymanie o jednej godzinie
    final_count = int(timeslots.get("final_rounds_simultaneous", 0) or 0)
    last_round = max(matches_by_round)
    stake_teams = {
        name for name, team in team_data.items()
        if team.get("championship_fight") or team.get("relegation_fight")
    }
    simultaneous: dict[int, list[int]] = defaultdict(list)
    if final_count > 0:
        for round_number, indices in matches_by_round.items():
            if round_number > last_round - final_count:
                stake = [i for i in indices if matches[i]["home"] in stake_teams or matches[i]["away"] in stake_teams]
                if len(stake) >= 2:
                    simultaneous[round_number] = stake
    shared_slot_matches = {i for indices in simultaneous.values() for i in indices}
    model = cp_model.CpModel()
    assignment = {}
    candidates_by_match: dict[int, list[tuple[int, date | None]]] = defaultdict(list)
    constraints_by_slot: dict[tuple[object, int], list] = defaultdict(list)
    risky_city_candidates: dict[tuple[object, str], list] = defaultdict(list)
    holiday_assignments = []
    foreign_collision_assignments = []
    score_by_fixture = [
        attractiveness(prepared, match["home"], match["away"])
        for match in matches
    ] if prepared else [50.0] * len(matches)
    hit_threshold = (
        prepared["config"]["hit_threshold"] if prepared else DEFAULT_ATTRACTIVENESS["hit_threshold"]
    )

    for match_index, match in enumerate(matches):
        home, away = match["home"], match["away"]
        home_data = team_data.get(home, {})
        event_blocked_slots = []
        eligible_slots = []
        for slot_index, slot in enumerate(slots):
            if slot["day"] not in _DAY_INDEX:
                continue
            actual_date = _slot_date_for_match(match, slot, calendar)
            if calendar is not None and actual_date is None:
                continue
            if (home in euro_teams or away in euro_teams) and slot["day"] in {"fri", "mon"}:
                continue
            if actual_date is not None and any(
                team in euro_teams
                and _is_european_rest_violation(actual_date, european_dates_by_team[team])
                for team in (home, away)
            ):
                continue
            home_data = team_data.get(home, {})
            if (
                actual_date is not None
                and actual_date.month in winter_months
                and home_data.get("floodlights") is False
                and home_data.get("evening_from")
                and slot["time"] >= home_data["evening_from"]
            ):
                continue
            conflicting_event = next(
                (
                    event for event in no_home_events_by_date.get(actual_date, [])
                    if _city_key(event["city"]) == _city_key(home_data.get("city", ""))
                ),
                None,
            )
            if conflicting_event:
                event_blocked_slots.append((slot_index, actual_date, conflicting_event))
                continue
            eligible_slots.append((slot_index, actual_date))

        if not eligible_slots and event_blocked_slots:
            eligible_slots = [(slot_index, actual_date) for slot_index, actual_date, _ in event_blocked_slots]
            event = event_blocked_slots[0][2]
            result.setdefault("warnings", []).append(
                f"Mecz {home}–{away} w dniu wydarzenia w mieście {event['city']}."
            )

        for slot_index, actual_date in eligible_slots:
            slot = slots[slot_index]
            variable = model.NewBoolVar(f"match_{match_index}_slot_{slot_index}")
            assignment[(match_index, slot_index)] = variable
            candidates_by_match[match_index].append((slot_index, actual_date))
            if actual_date in avoided_holidays:
                holiday_assignments.append(variable)
            if (
                actual_date is not None
                and score_by_fixture[match_index] >= hit_threshold
                and _foreign_match_collisions(
                    actual_date,
                    slot["time"],
                    foreign_matches_by_date.get(actual_date, []),
                )
            ):
                foreign_collision_assignments.append(variable)
            if match_index in shared_slot_matches:
                continue  # wspólny slot: pojemność i limit miasta nie dotyczą (decyzja ligi)
            slot_day = actual_date if actual_date is not None else ("round", match["round"])
            constraints_by_slot[(slot_day, slot_index)].append(variable)
            # bezpieczeństwo: w jednym mieście najwyżej jeden mecz u siebie tego samego dnia (obciążenie policji)
            home_city = home_data.get("city")
            if home_city:
                same_day = actual_date if actual_date is not None else ("round", match["round"], slot["day"])
                risky_city_candidates[(same_day, home_city)].append(variable)
        if not candidates_by_match[match_index]:
            raise TimeslotAssignmentError(
                f"Nie ma dostępnego slotu dla meczu {home} – {away} w kolejce {match['round']}."
            )
        model.Add(sum(assignment[(match_index, slot)] for slot, _ in candidates_by_match[match_index]) == 1)

    for round_number, indices in matches_by_round.items():
        available_slots = {
            (actual_date if actual_date is not None else ("round", round_number), slot_index)
            for match_index in indices
            for slot_index, actual_date in candidates_by_match[match_index]
        }
        needed = len([i for i in indices if i not in shared_slot_matches]) + (1 if simultaneous.get(round_number) else 0)
        if len(available_slots) < needed:
            raise TimeslotAssignmentError(
                f"Za mało dostępnych slotów: kolejka {round_number} potrzebuje {needed} slotów, "
                f"a po uwzględnieniu reguł dostępnych jest {len(available_slots)} slotów."
            )

    for (_, slot_index), variables in constraints_by_slot.items():
        model.Add(sum(variables) <= int(slots[slot_index].get("capacity", 1)))
    for round_number, stake in simultaneous.items():
        chosen = [model.NewBoolVar(f"shared_{round_number}_{slot_index}") for slot_index in range(len(slots))]
        model.AddExactlyOne(chosen)
        for match_index in stake:
            for slot_index in range(len(slots)):
                if (match_index, slot_index) in assignment:
                    model.Add(assignment[(match_index, slot_index)] == chosen[slot_index])
                else:
                    model.Add(chosen[slot_index] == 0)
    for variables in risky_city_candidates.values():
        model.AddAtMostOne(variables)

    # limity występów w slotach top: domyślnie 60–150% średniej, żeby hity mogły trafiać na najlepsze godziny
    top_per_round = sum(1 for slot in slots if slot.get("value", 0) >= 3 and not slot.get("reserve", False))
    team_count = len({team for match in matches for team in (match["home"], match["away"])}) or 1
    average_top = len(matches_by_round) * top_per_round * 2 / team_count
    top_min = int(timeslots.get("tv_top_min_per_team", int(average_top * 0.6)))
    top_max = int(timeslots.get("tv_top_max_per_team", -(-int(average_top * 15) // 10)))
    appearances: dict[str, list] = defaultdict(list)
    for match_index, match in enumerate(matches):
        appearances[match["home"]].append(match_index)
        appearances[match["away"]].append(match_index)
    for team, team_matches in appearances.items():
        lower = min(top_min, len(team_matches))
        upper = min(top_max, len(team_matches))
        top_assignments = [
            assignment[(match_index, slot_index)]
            for match_index in team_matches
            for slot_index, slot in enumerate(slots)
            if slot.get("value", 0) >= 3 and (match_index, slot_index) in assignment
        ]
        model.Add(sum(top_assignments) >= lower)
        model.Add(sum(top_assignments) <= upper)

    reserve_assignments = [
        assignment[(match_index, slot_index)]
        for (match_index, slot_index) in assignment
        if slots[slot_index].get("reserve", False)
    ]
    model.Minimize(sum(reserve_assignments))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(0.1, time_limit * 0.35)
    solver.parameters.num_search_workers = 2
    status = solver.Solve(model)
    if status == cp_model.INFEASIBLE:
        raise TimeslotAssignmentError(
            "Nie można przydzielić slotów z zachowaniem reguł dostępności i limitów TV."
        )
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise TimeslotAssignmentError("Nie znaleziono wykonalnego przydziału slotów w dostępnym limicie czasu.")
    min_reserves = sum(solver.Value(variable) for variable in reserve_assignments)
    model.Add(sum(reserve_assignments) == min_reserves)
    total_attractiveness = sum(
        int(round(score_by_fixture[match_index] * 10)) * slots[slot_index]["value"] * variable
        for (match_index, slot_index), variable in assignment.items()
    )
    holiday_penalty = len(matches) * 3000 + 1
    foreign_match_penalty = len(matches) * 3000 + 1
    model.Maximize(
        total_attractiveness
        - holiday_penalty * sum(holiday_assignments)
        - foreign_match_penalty * sum(foreign_collision_assignments)
    )
    solver.parameters.max_time_in_seconds = max(0.1, time_limit * 0.65)
    status = solver.Solve(model)
    if status == cp_model.INFEASIBLE:
        raise TimeslotAssignmentError("Nie udało się zoptymalizować przydziału slotów.")
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise TimeslotAssignmentError("Nie znaleziono zoptymalizowanego przydziału slotów w dostępnym limicie czasu.")

    for (match_index, slot_index), variable in assignment.items():
        if not solver.Value(variable):
            continue
        slot = slots[slot_index]
        match = matches[match_index]
        actual_date = _slot_date_for_match(match, slot, calendar)
        if actual_date is not None:
            match["date"] = actual_date.isoformat()
        match["day"] = slot["day"]
        match["time"] = slot["time"]
        match["slot"] = f"{slot['day']} {slot['time']}"
        match["slot_value"] = slot.get("value", 0)
        if score_by_fixture[match_index] >= hit_threshold and actual_date is not None:
            collisions = _foreign_match_collisions(
                actual_date,
                slot["time"],
                foreign_matches_by_date.get(actual_date, []),
            )
            if collisions:
                match["foreign_match_conflicts"] = [
                    {
                        "competition": fixture["competition"],
                        "home": fixture["home"],
                        "away": fixture["away"],
                        "date": fixture["date"],
                        "time": fixture["time"],
                        "confirmed": fixture["confirmed"],
                    }
                    for fixture in collisions
                ]
                for fixture in collisions:
                    estimate_note = "" if fixture["confirmed"] else " (godzina szacunkowa)"
                    warning = (
                        f"Hit {match['home']}–{match['away']} o {slot['time']} nakłada się na "
                        f"{fixture['competition']}: {fixture['home']}–{fixture['away']} "
                        f"({fixture['date']} {fixture['time']}{estimate_note})."
                    )
                    if warning not in result.setdefault("warnings", []):
                        result["warnings"].append(warning)

    if calendar is None and winter_months and any(
        team.get("floodlights") is False for team in team_data.values()
    ):
        result.setdefault("warnings", []).append(
            "Nie sprawdzono oświetlenia: reguła wymaga dat meczów z --calendar."
        )
    return result
