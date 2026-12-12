from __future__ import annotations

from datetime import date, timedelta


class CalendarSchedulingError(ValueError):
    def __init__(self, missing: int, round_count: int) -> None:
        super().__init__(
            f"Brakuje terminów kalendarza: potrzeba {round_count} kolejek, "
            f"a dostępnych jest o {missing} mniej."
        )
        self.missing = missing
        self.round_count = round_count


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _date_in_ranges(candidate: date, ranges: list[dict]) -> bool:
    for period in ranges:
        start = _parse_date(period["from"])
        end = _parse_date(period["to"])
        if start <= candidate <= end:
            return True
    return False


def _one_date_per_week(candidates: list[date], priority: tuple[int, ...]) -> list[date]:
    by_week: dict[date, list[date]] = {}
    for candidate in candidates:
        week_start = candidate - timedelta(days=candidate.weekday())
        by_week.setdefault(week_start, []).append(candidate)
    preferred_weekdays = {weekday: index for index, weekday in enumerate(priority)}
    return [
        min(
            by_week[week_start],
            key=lambda candidate: preferred_weekdays[candidate.weekday()],
        )
        for week_start in sorted(by_week)
    ]


def available_weekend_dates(calendar: dict) -> list[date]:
    season = calendar["season"]
    start = _parse_date(season["start"])
    end = _parse_date(season["end"])

    blocked = calendar.get("blocked", [])
    national_windows = calendar.get("national_team_windows", [])
    avoided_holidays = {
        _parse_date(item["date"])
        for item in calendar.get("public_holidays", [])
        if item.get("avoid", False)
    }

    candidates = []
    candidate = start
    while candidate <= end:
        if candidate.weekday() in (4, 5, 6):
            if (
                candidate not in avoided_holidays
                and not _date_in_ranges(candidate, blocked)
                and not _date_in_ranges(candidate, national_windows)
            ):
                candidates.append(candidate)
        candidate += timedelta(days=1)
    return _one_date_per_week(candidates, (4, 5, 6))


def available_midweek_dates(calendar: dict) -> list[date]:
    if not calendar.get("midweek_allowed", False):
        return []
    season = calendar["season"]
    start = _parse_date(season["start"])
    end = _parse_date(season["end"])
    blocked = calendar.get("blocked", [])
    national_windows = calendar.get("national_team_windows", [])
    avoided_holidays = {
        _parse_date(item["date"])
        for item in calendar.get("public_holidays", [])
        if item.get("avoid", False)
    }

    candidates = []
    candidate = start
    while candidate <= end:
        if candidate.weekday() in (1, 2):
            if (
                candidate not in avoided_holidays
                and not _date_in_ranges(candidate, blocked)
                and not _date_in_ranges(candidate, national_windows)
            ):
                candidates.append(candidate)
        candidate += timedelta(days=1)
    return _one_date_per_week(candidates, (1, 2))


def assign_round_dates(calendar: dict, round_count: int) -> list[date]:
    weekends = available_weekend_dates(calendar)
    if len(weekends) >= round_count:
        return weekends[:round_count]

    terms = weekends + available_midweek_dates(calendar)
    terms.sort()
    terms = list(dict.fromkeys(terms))
    if len(terms) >= round_count:
        return terms[:round_count]

    raise CalendarSchedulingError(round_count - len(terms), round_count)


def build_calendar_plan(calendar: dict, round_count: int) -> dict:
    round_dates = assign_round_dates(calendar, round_count)
    round_dates_by_number = [
        {"round": index, "date": value.isoformat()}
        for index, value in enumerate(round_dates, start=1)
    ]

    local_event_wishes = []
    for event in calendar.get("local_events", []):
        event_date = _parse_date(event["date"])
        nearest = min(
            round_dates,
            key=lambda candidate: (abs((candidate - event_date).days), candidate),
        )
        local_event_wishes.append({
            "date": event["date"],
            "name": event["name"],
            "wish": event.get("wish"),
            "team": event.get("team"),
            "city": event.get("city"),
            "round": round_dates.index(nearest) + 1,
        })

    european_dates = []
    for entry in calendar.get("european_dates", []):
        for event_date in entry.get("dates", []):
            european_dates.append({
                "competition": entry["competition"],
                "stage": entry["stage"],
                "date": event_date,
            })

    return {
        "round_dates": round_dates_by_number,
        "local_event_wishes": local_event_wishes,
        "european_dates": european_dates,
    }


def apply_calendar_to_result(result: dict, calendar: dict) -> dict:
    if result.get("status") != "FEASIBLE":
        return result

    rounds = [match["round"] for match in result.get("matches", [])]
    round_count = max(rounds) if rounds else calendar["season"].get("rounds", 0)
    try:
        plan = build_calendar_plan(calendar, round_count)
    except CalendarSchedulingError as error:
        return {
            "status": "INVALID_INPUT",
            "reason": str(error),
            "calendar": {
                "missing_rounds": error.missing,
                "required_rounds": error.round_count,
            },
        }

    dates = {item["round"]: item["date"] for item in plan["round_dates"]}
    for match in result["matches"]:
        match["date"] = dates[match["round"]]

    result["calendar"] = plan
    return result
