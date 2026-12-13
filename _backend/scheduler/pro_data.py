"""Validation for the optional PRO data files."""
from __future__ import annotations

import math
import re
from datetime import date


_DAYS = {"tue", "wed", "fri", "sat", "sun", "mon"}
_TIME = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


def _object(value, path: str, errors: list[str]) -> dict:
    if not isinstance(value, dict):
        errors.append(f"{path} musi być obiektem JSON.")
        return {}
    return value


def _array(value, path: str, errors: list[str], required: bool = False) -> list:
    if value is None and not required:
        return []
    if not isinstance(value, list):
        errors.append(f"{path} musi być listą.")
        return []
    return value


def _text(value, path: str, errors: list[str], required: bool = True) -> None:
    if value is None and not required:
        return
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{path} musi być niepustym tekstem.")


def _number(
    value,
    path: str,
    errors: list[str],
    *,
    required: bool = False,
    minimum: float | None = None,
    maximum: float | None = None,
    integer: bool = False,
) -> None:
    if value is None and not required:
        return
    valid = (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and (isinstance(value, int) or math.isfinite(value))
    )
    if integer:
        valid = valid and isinstance(value, int)
    if valid and minimum is not None:
        valid = value >= minimum
    if valid and maximum is not None:
        valid = value <= maximum
    if not valid:
        bounds = ""
        if minimum is not None and maximum is not None:
            bounds = f" z zakresu {minimum}–{maximum}"
        elif minimum is not None:
            bounds = f" nie mniejszą niż {minimum}"
        errors.append(f"{path} musi być {'liczbą całkowitą' if integer else 'liczbą'}{bounds}.")


def _boolean(value, path: str, errors: list[str], required: bool = False) -> None:
    if value is None and not required:
        return
    if not isinstance(value, bool):
        errors.append(f"{path} musi mieć wartość true albo false.")


def _date(value, path: str, errors: list[str], required: bool = True) -> date | None:
    if value is None and not required:
        return None
    if not isinstance(value, str):
        errors.append(f"{path} musi być datą w formacie RRRR-MM-DD.")
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        errors.append(f"{path} musi być poprawną datą w formacie RRRR-MM-DD.")
        return None
    if parsed.isoformat() != value:
        errors.append(f"{path} musi być w formacie RRRR-MM-DD.")
        return None
    return parsed


def _date_range(item: dict, path: str, start_key: str, end_key: str, errors: list[str]) -> None:
    start = _date(item.get(start_key), f"{path}.{start_key}", errors)
    end = _date(item.get(end_key), f"{path}.{end_key}", errors)
    if start is not None and end is not None and start > end:
        errors.append(f"{path}.{start_key} nie może być później niż {path}.{end_key}.")


def _team_data(data: dict, errors: list[str]) -> None:
    teams = _array(data.get("teams"), "teams", errors, required=True)
    if not teams:
        errors.append("teams musi zawierać co najmniej jedną drużynę.")
    names: set[str] = set()
    for index, value in enumerate(teams):
        path = f"teams[{index}]"
        team = _object(value, path, errors)
        for field in ("name", "city", "stadium"):
            _text(team.get(field), f"{path}.{field}", errors)
        name = team.get("name")
        if isinstance(name, str) and name.strip():
            if name in names:
                errors.append(f"{path}.name powtarza nazwę drużyny {name!r}.")
            names.add(name)
        _number(team.get("lat"), f"{path}.lat", errors, required=True, minimum=-90, maximum=90)
        _number(team.get("lon"), f"{path}.lon", errors, required=True, minimum=-180, maximum=180)
        _number(team.get("capacity"), f"{path}.capacity", errors, required=True, minimum=1, integer=True)
        _boolean(team.get("floodlights"), f"{path}.floodlights", errors, required=True)
        _number(team.get("power_rating"), f"{path}.power_rating", errors, minimum=0, maximum=100)
        _text(team.get("evening_from"), f"{path}.evening_from", errors, required=False)
        if "evening_from" in team and not _TIME.fullmatch(str(team["evening_from"])):
            errors.append(f"{path}.evening_from musi być godziną w formacie GG:MM.")
        for field in ("plays_in_europe", "championship_fight", "relegation_fight"):
            _boolean(team.get(field), f"{path}.{field}", errors)
        _text(team.get("europe_competition"), f"{path}.europe_competition", errors, required=False)
        _number(team.get("attendance_2026_27_so_far"), f"{path}.attendance_2026_27_so_far", errors, minimum=0, integer=True)
        _number(team.get("stadium_fill"), f"{path}.stadium_fill", errors, minimum=0, maximum=1)
        _number(team.get("stadium_fill_seasons"), f"{path}.stadium_fill_seasons", errors, minimum=0, integer=True)
        _number(team.get("tv_viewers"), f"{path}.tv_viewers", errors, minimum=0, integer=True)
        _text(team.get("timezone"), f"{path}.timezone", errors, required=False)
        _number(team.get("city_population_mln"), f"{path}.city_population_mln", errors, minimum=0)
        if "attendance" in team:
            attendance = _object(team["attendance"], f"{path}.attendance", errors)
            for season, attendance_value in attendance.items():
                _number(attendance_value, f"{path}.attendance.{season}", errors, minimum=0, integer=True)

    for field in ("derbies", "shared_stadiums"):
        for index, pair in enumerate(_array(data.get(field), field, errors)):
            path = f"{field}[{index}]"
            values = _array(pair, path, errors, required=True)
            if len(values) != 2:
                errors.append(f"{path} musi zawierać dokładnie dwie nazwy drużyn.")
                continue
            for team_name in values:
                _text(team_name, path, errors)
                if isinstance(team_name, str) and team_name not in names:
                    errors.append(f"{path} wskazuje nieznaną drużynę {team_name!r}.")
            if values[0] == values[1]:
                errors.append(f"{path} musi wskazywać dwie różne drużyny.")

    for index, value in enumerate(_array(data.get("wishes"), "wishes", errors)):
        path = f"wishes[{index}]"
        wish = _object(value, path, errors)
        _text(wish.get("team"), f"{path}.team", errors)
        if isinstance(wish.get("team"), str) and wish["team"] not in names:
            errors.append(f"{path}.team wskazuje nieznaną drużynę {wish['team']!r}.")
        _text(wish.get("type"), f"{path}.type", errors)
        if isinstance(wish.get("type"), str) and wish["type"] not in {"away_only", "home", "home_on"}:
            errors.append(f"{path}.type musi być jednym z: away_only, home, home_on.")
        _date_range(wish, path, "from", "to", errors)
        _text(wish.get("reason"), f"{path}.reason", errors)

    if "attractiveness" in data:
        path = "attractiveness"
        config = _object(data["attractiveness"], path, errors)
        if "weights" in config:
            weights = _object(config["weights"], f"{path}.weights", errors)
            weight_names = (
                "power_rating", "attendance", "tv_viewers", "stadium_fill", "attendance_trend"
            )
            total = 0.0
            for name in weight_names:
                _number(weights.get(name), f"{path}.weights.{name}", errors, minimum=0)
                value = weights.get(name, 0)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    total += value
            if weights and total <= 0:
                errors.append(f"{path}.weights musi zawierać co najmniej jedną dodatnią wagę.")
        for field in ("derby_bonus", "stakes_bonus", "hit_threshold"):
            _number(config.get(field), f"{path}.{field}", errors, minimum=0, maximum=100)
        for field in ("hit_balance_weight", "wish_weight", "showcase_weight", "calm_max_hits"):
            _number(config.get(field), f"{path}.{field}", errors, minimum=0, integer=True)
        _number(config.get("calm_rounds"), f"{path}.calm_rounds", errors, minimum=0, maximum=5, integer=True)
        _number(config.get("stakes_rounds"), f"{path}.stakes_rounds", errors, minimum=3, maximum=5, integer=True)
        _number(config.get("break_slack"), f"{path}.break_slack", errors, minimum=0, maximum=2, integer=True)


def _referee_data(data: dict, errors: list[str]) -> None:
    _number(data.get("referee_rest_window"), "referee_rest_window", errors, minimum=1, integer=True)
    _number(data.get("referee_max_in_window"), "referee_max_in_window", errors, minimum=1, integer=True)
    rest_window = data.get("referee_rest_window", 4)
    max_in_window = data.get("referee_max_in_window", 3)
    if (
        isinstance(rest_window, int) and not isinstance(rest_window, bool)
        and isinstance(max_in_window, int) and not isinstance(max_in_window, bool)
        and max_in_window > rest_window
    ):
        errors.append("referee_max_in_window nie może być większe niż referee_rest_window.")
    referees = _array(data.get("referees"), "referees", errors, required=True)
    ids: set[str] = set()
    for index, value in enumerate(referees):
        path = f"referees[{index}]"
        referee = _object(value, path, errors)
        for field in ("id", "name", "city"):
            _text(referee.get(field), f"{path}.{field}", errors)
        referee_id = referee.get("id")
        if isinstance(referee_id, str) and referee_id.strip():
            if referee_id in ids:
                errors.append(f"{path}.id powtarza identyfikator sędziego {referee_id!r}.")
            ids.add(referee_id)
        _number(referee.get("lat"), f"{path}.lat", errors, required=True, minimum=-90, maximum=90)
        _number(referee.get("lon"), f"{path}.lon", errors, required=True, minimum=-180, maximum=180)
        _number(referee.get("rating"), f"{path}.rating", errors, required=True, minimum=0, maximum=100)
        _number(referee.get("max_matches"), f"{path}.max_matches", errors, minimum=1, integer=True)
        for day_index, unavailable in enumerate(_array(referee.get("unavailable"), f"{path}.unavailable", errors, required=True)):
            _date(unavailable, f"{path}.unavailable[{day_index}]", errors)


def _calendar_data(data: dict, errors: list[str]) -> None:
    season = _object(data.get("season"), "season", errors)
    _text(season.get("name"), "season.name", errors)
    _date_range(season, "season", "start", "end", errors)
    _number(season.get("rounds"), "season.rounds", errors, required=True, minimum=1, integer=True)
    _boolean(data.get("midweek_allowed"), "midweek_allowed", errors)

    for field in ("blocked", "national_team_windows"):
        for index, value in enumerate(_array(data.get(field), field, errors)):
            path = f"{field}[{index}]"
            item = _object(value, path, errors)
            _date_range(item, path, "from", "to", errors)
            label = "reason" if field == "blocked" else "name"
            _text(item.get(label), f"{path}.{label}", errors, required=False)
            if field == "national_team_windows":
                _number(item.get("matches"), f"{path}.matches", errors, minimum=0, integer=True)

    for index, value in enumerate(_array(data.get("european_dates"), "european_dates", errors)):
        path = f"european_dates[{index}]"
        item = _object(value, path, errors)
        _text(item.get("competition"), f"{path}.competition", errors)
        _text(item.get("stage"), f"{path}.stage", errors)
        for date_index, day in enumerate(_array(item.get("dates"), f"{path}.dates", errors, required=True)):
            _date(day, f"{path}.dates[{date_index}]", errors)

    for index, value in enumerate(_array(data.get("public_holidays"), "public_holidays", errors)):
        path = f"public_holidays[{index}]"
        item = _object(value, path, errors)
        _date(item.get("date"), f"{path}.date", errors)
        _text(item.get("name"), f"{path}.name", errors)
        _boolean(item.get("avoid"), f"{path}.avoid", errors)

    for index, value in enumerate(_array(data.get("local_events"), "local_events", errors)):
        path = f"local_events[{index}]"
        item = _object(value, path, errors)
        _date(item.get("date"), f"{path}.date", errors)
        _text(item.get("name"), f"{path}.name", errors)
        for field in ("city", "team", "wish", "effect"):
            if field in item:
                _text(item[field], f"{path}.{field}", errors)
        if isinstance(item.get("wish"), str) and item["wish"] not in {"home", "showcase", "no_home"}:
            errors.append(f"{path}.wish musi być jednym z: home, showcase, no_home.")
        if item.get("wish") == "no_home" and not item.get("city"):
            errors.append(f"{path}.city jest wymagane dla wish no_home.")

    for index, value in enumerate(_array(data.get("foreign_matches"), "foreign_matches", errors)):
        path = f"foreign_matches[{index}]"
        fixture = _object(value, path, errors)
        for field in ("competition", "home", "away"):
            _text(fixture.get(field), f"{path}.{field}", errors)
        _date(fixture.get("date"), f"{path}.date", errors)
        _text(fixture.get("time"), f"{path}.time", errors)
        if isinstance(fixture.get("time"), str) and not _TIME.fullmatch(fixture["time"]):
            errors.append(f"{path}.time musi być godziną w formacie GG:MM.")
        _boolean(fixture.get("confirmed"), f"{path}.confirmed", errors, required=True)
        if fixture.get("home") == fixture.get("away") and fixture.get("home"):
            errors.append(f"{path}.home i {path}.away muszą wskazywać różne drużyny.")


def _timeslot_data(data: dict, errors: list[str]) -> None:
    slots = _array(data.get("slots"), "slots", errors, required=True)
    if not slots:
        errors.append("slots musi zawierać co najmniej jeden termin.")
    seen: set[tuple[str, str]] = set()
    for index, value in enumerate(slots):
        path = f"slots[{index}]"
        slot = _object(value, path, errors)
        _text(slot.get("day"), f"{path}.day", errors)
        day = slot.get("day")
        if isinstance(day, str) and day not in _DAYS:
            errors.append(f"{path}.day musi być jednym z: {', '.join(sorted(_DAYS))}.")
        _text(slot.get("time"), f"{path}.time", errors)
        time_value = slot.get("time")
        if isinstance(time_value, str) and not _TIME.fullmatch(time_value):
            errors.append(f"{path}.time musi być godziną w formacie GG:MM.")
        _number(slot.get("value"), f"{path}.value", errors, required=True, minimum=1, maximum=3, integer=True)
        _boolean(slot.get("reserve"), f"{path}.reserve", errors)
        _number(slot.get("capacity"), f"{path}.capacity", errors, minimum=1, integer=True)
        if isinstance(day, str) and isinstance(time_value, str):
            key = (day, time_value)
            if key in seen:
                errors.append(f"{path} powtarza slot {day} {time_value}.")
            seen.add(key)

    months = _array(data.get("winter_months"), "winter_months", errors)
    for index, month in enumerate(months):
        _number(month, f"winter_months[{index}]", errors, required=True, minimum=1, maximum=12, integer=True)
    valid_months = [month for month in months if isinstance(month, int) and not isinstance(month, bool)]
    if len(set(valid_months)) != len(valid_months):
        errors.append("winter_months nie może zawierać powtórzonych miesięcy.")
    _number(data.get("final_rounds_simultaneous"), "final_rounds_simultaneous", errors, minimum=0, maximum=5, integer=True)
    for field in ("tv_top_min_per_team", "tv_top_max_per_team"):
        _number(data.get(field), field, errors, minimum=0, integer=True)
    minimum = data.get("tv_top_min_per_team", 0)
    maximum = data.get("tv_top_max_per_team", 10**9)
    if (
        isinstance(minimum, int) and not isinstance(minimum, bool)
        and isinstance(maximum, int) and not isinstance(maximum, bool)
        and minimum > maximum
    ):
        errors.append("tv_top_min_per_team nie może być większe niż tv_top_max_per_team.")


def validate_pro_data(kind: str, value) -> list[str]:
    """Return Polish validation errors for one optional PRO JSON document."""
    errors: list[str] = []
    data = _object(value, "dokument", errors)
    validators = {
        "teams": _team_data,
        "referees": _referee_data,
        "calendar": _calendar_data,
        "timeslots": _timeslot_data,
    }
    validator = validators.get(kind)
    if validator is None:
        raise ValueError(f"Nieznany typ danych PRO: {kind}")
    validator(data, errors)
    return errors
