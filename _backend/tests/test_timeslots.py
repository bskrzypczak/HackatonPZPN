import pytest

from scheduler.timeslots import TimeslotAssignmentError, assign_match_slots


def _teams(names, **overrides):
    return {
        "teams": [
            {
                "name": name,
                "city": overrides.get(name, {}).get("city", name),
                "floodlights": overrides.get(name, {}).get("floodlights", True),
                "evening_from": overrides.get(name, {}).get("evening_from", "18:00"),
                "power_rating": 50,
                "derbies": [],
                **overrides.get(name, {}),
            }
            for name in names
        ],
        "derbies": [],
    }


def _calendar(start, end):
    return {
        "season": {"start": start, "end": end},
        "blocked": [],
        "national_team_windows": [],
        "public_holidays": [],
        "european_dates": [],
    }


def test_season_assignment_obeys_per_team_top_slot_limits():
    matches = [
        {"round": 1, "home": "A", "away": "B"},
        {"round": 1, "home": "C", "away": "D"},
        {"round": 2, "home": "C", "away": "D"},
        {"round": 2, "home": "A", "away": "B"},
    ]
    result = assign_match_slots(
        {"status": "FEASIBLE", "matches": matches},
        _teams("ABCD"),
        None,
        {
            "slots": [
                {"day": "sat", "time": "17:30", "value": 3},
                {"day": "sun", "time": "14:45", "value": 1},
            ],
            "winter_months": [],
            "tv_top_min_per_team": 1,
            "tv_top_max_per_team": 1,
        },
    )

    top_counts = {team: 0 for team in "ABCD"}
    for match in result["matches"]:
        if match["slot"] == "sat 17:30":
            top_counts[match["home"]] += 1
            top_counts[match["away"]] += 1
    assert top_counts == {team: 1 for team in "ABCD"}


def test_european_rest_and_winter_lighting_remove_ineligible_slots():
    euro_result = assign_match_slots(
        {
            "status": "FEASIBLE",
            "matches": [{"round": 1, "date": "2026-07-31", "home": "A", "away": "B"}],
        },
        _teams("AB", A={"plays_in_europe": True}),
        {
            **_calendar("2026-07-31", "2026-08-03"),
            "european_dates": [{"dates": ["2026-07-30"]}],
        },
        {
            "slots": [
                {"day": "sat", "time": "17:30", "value": 1},
            ],
            "winter_months": [],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 1,
        },
    )
    assert euro_result["matches"][0]["date"] == "2026-08-01"
    assert euro_result["matches"][0]["day"] == "sat"

    lit_result = assign_match_slots(
        {
            "status": "FEASIBLE",
            "matches": [{"round": 1, "date": "2026-11-06", "home": "A", "away": "B"}],
        },
        _teams("AB", A={"floodlights": False, "evening_from": "18:00"}),
        _calendar("2026-11-06", "2026-11-08"),
        {
            "slots": [
                {"day": "sat", "time": "20:15", "value": 1},
                {"day": "sun", "time": "14:45", "value": 1},
            ],
            "winter_months": [11],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 1,
        },
    )
    assert lit_result["matches"][0]["date"] == "2026-11-08"
    assert lit_result["matches"][0]["time"] == "14:45"


def test_same_city_derbies_are_not_assigned_on_the_same_day():
    teams = _teams("ABCD", A={"city": "Miasto"}, B={"city": "Miasto"},
                   C={"city": "Miasto"}, D={"city": "Miasto"})
    teams["derbies"] = [["A", "B"], ["C", "D"]]
    result = assign_match_slots(
        {
            "status": "FEASIBLE",
            "matches": [
                {"round": 1, "date": "2026-07-31", "home": "A", "away": "B"},
                {"round": 1, "date": "2026-07-31", "home": "C", "away": "D"},
            ],
        },
        teams,
        _calendar("2026-07-31", "2026-08-02"),
        {
            "slots": [
                {"day": "fri", "time": "18:00", "value": 1},
                {"day": "sat", "time": "17:30", "value": 1},
            ],
            "winter_months": [],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 1,
        },
    )

    assert result["matches"][0]["date"] != result["matches"][1]["date"]


def test_slot_shortage_has_a_readable_error():
    with pytest.raises(TimeslotAssignmentError, match="Za mało slotów.*kolejka 1"):
        assign_match_slots(
            {
                "status": "FEASIBLE",
                "matches": [
                    {"round": 1, "home": "A", "away": "B"},
                    {"round": 1, "home": "C", "away": "D"},
                ],
            },
            None,
            None,
            {
                "slots": [{"day": "sat", "time": "17:30", "value": 3}],
                "winter_months": [],
                "tv_top_min_per_team": 0,
                "tv_top_max_per_team": 1,
            },
        )


def test_local_event_avoids_home_slot_in_same_city():
    teams = _teams("AB", A={"city": "Poznań"})
    calendar = _calendar("2026-07-31", "2026-08-01")
    calendar["local_events"] = [{
        "date": "2026-08-01", "city": " POZNAŃ ", "wish": "no_home", "name": "Koncert"
    }]
    result = assign_match_slots(
        {
            "status": "FEASIBLE",
            "matches": [{"round": 1, "date": "2026-07-31", "home": "A", "away": "B"}],
        },
        teams,
        calendar,
        {
            "slots": [
                {"day": "fri", "time": "18:00", "value": 1},
                {"day": "sat", "time": "17:30", "value": 3},
            ],
            "winter_months": [],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 2,
        },
    )

    assert result["matches"][0]["date"] == "2026-07-31"


def test_local_event_fallback_warns_when_no_alternative_slot_exists():
    calendar = _calendar("2026-07-31", "2026-08-01")
    calendar["local_events"] = [{
        "date": "2026-08-01", "city": "A", "wish": "no_home", "name": "Koncert"
    }]
    result = assign_match_slots(
        {
            "status": "FEASIBLE",
            "matches": [{"round": 1, "date": "2026-07-31", "home": "A", "away": "B"}],
        },
        _teams("AB"),
        calendar,
        {
            "slots": [{"day": "sat", "time": "17:30", "value": 3}],
            "winter_months": [],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 2,
        },
    )

    assert result["matches"][0]["date"] == "2026-08-01"
    assert any("Mecz A–B" in warning and "mieście A" in warning for warning in result["warnings"])


def _hit_teams():
    teams = _teams("AB", A={"power_rating": 100}, B={"power_rating": 100})
    teams["derbies"] = [["A", "B"]]
    return teams


def test_hit_prefers_a_slot_outside_a_foreign_fixture():
    calendar = _calendar("2026-07-31", "2026-08-02")
    calendar["foreign_matches"] = [{
        "competition": "La Liga",
        "home": "Barcelona",
        "away": "Real Madrid",
        "date": "2026-08-01",
        "time": "17:00",
        "confirmed": True,
    }]
    result = assign_match_slots(
        {
            "status": "FEASIBLE",
            "matches": [{"round": 1, "date": "2026-07-31", "home": "A", "away": "B"}],
        },
        _hit_teams(),
        calendar,
        {
            "slots": [
                {"day": "sat", "time": "17:30", "value": 3},
                {"day": "sun", "time": "14:45", "value": 1},
            ],
            "winter_months": [],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 2,
        },
    )

    assert result["matches"][0]["date"] == "2026-08-02"
    assert "foreign_match_conflicts" not in result["matches"][0]


def test_unavoidable_foreign_fixture_collision_is_reported():
    calendar = _calendar("2026-07-31", "2026-08-01")
    calendar["foreign_matches"] = [{
        "competition": "Serie A",
        "home": "Inter",
        "away": "Milan",
        "date": "2026-08-01",
        "time": "17:00",
        "confirmed": False,
    }]
    result = assign_match_slots(
        {
            "status": "FEASIBLE",
            "matches": [{"round": 1, "date": "2026-07-31", "home": "A", "away": "B"}],
        },
        _hit_teams(),
        calendar,
        {
            "slots": [{"day": "sat", "time": "17:30", "value": 3}],
            "winter_months": [],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 2,
        },
    )

    assert result["matches"][0]["foreign_match_conflicts"][0]["competition"] == "Serie A"
    assert any("godzina szacunkowa" in warning for warning in result["warnings"])
