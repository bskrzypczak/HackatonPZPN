import pytest

from scheduler.calendar import (
    CalendarSchedulingError,
    apply_calendar_to_result,
    assign_round_dates,
    build_calendar_plan,
)


def calendar_document():
    return {
        "season": {
            "name": "2026/27",
            "start": "2026-07-24",
            "end": "2026-09-06",
            "rounds": 6,
        },
        "midweek_allowed": True,
        "blocked": [
            {"from": "2026-08-01", "to": "2026-08-09", "reason": "przerwa"},
        ],
        "national_team_windows": [],
        "european_dates": [
            {"competition": "UEL", "stage": "MD1", "dates": ["2026-08-13"]},
        ],
        "public_holidays": [],
        "local_events": [
            {"date": "2026-08-15", "team": "Legia", "wish": "home", "name": "Święto"},
        ],
    }


def test_assign_round_dates_skips_blocked_weekends_and_uses_midweek():
    calendar = calendar_document()
    dates = assign_round_dates(calendar, 6)
    assert len(dates) == 6
    assert all(date.isoformat() not in {"2026-08-01", "2026-08-02"} for date in dates)
    assert max(dates) <= __import__("datetime").date(2026, 9, 6)
    weeks = {day - __import__("datetime").timedelta(days=day.weekday()) for day in dates}
    assert len(weeks) == len(dates)


def test_calendar_plan_contains_round_dates_european_dates_and_local_wish():
    calendar = calendar_document()
    plan = build_calendar_plan(calendar, 6)
    assert len(plan["round_dates"]) == 6
    assert plan["european_dates"][0]["competition"] == "UEL"
    wish = plan["local_event_wishes"][0]
    assert wish["team"] == "Legia"
    assert 1 <= wish["round"] <= 6


def test_calendar_shortage_has_readable_message():
    calendar = calendar_document()
    calendar["season"]["end"] = "2026-07-26"
    calendar["midweek_allowed"] = False
    with pytest.raises(CalendarSchedulingError, match="Brakuje terminów kalendarza"):
        assign_round_dates(calendar, 4)


def test_apply_calendar_adds_dates_only_to_matches():
    calendar = calendar_document()
    result = {
        "status": "FEASIBLE",
        "matches": [
            {"round": 1, "home": "Legia", "away": "Lech"},
            {"round": 2, "home": "Lech", "away": "Legia"},
        ],
    }
    updated = apply_calendar_to_result(result, calendar)
    assert updated["matches"][0]["date"]
    assert "calendar" in updated
