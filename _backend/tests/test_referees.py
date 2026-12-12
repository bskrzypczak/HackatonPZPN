import pytest

from scheduler.referees import (
    MIN_TEAM_REFEREE_GAP,
    RefereeAssignmentError,
    assign_referees,
)


def _teams(names, **overrides):
    return {
        "teams": [
            {
                "name": name,
                "city": name,
                "lat": 52 + index * 0.1,
                "lon": 19 + index * 0.1,
                **overrides.get(name, {}),
            }
            for index, name in enumerate(names)
        ],
    }


def _referee(identifier, city, *, lat=54, lon=20, rating=80, unavailable=None):
    return {
        "id": identifier,
        "name": identifier,
        "city": city,
        "lat": lat,
        "lon": lon,
        "rating": rating,
        "unavailable": unavailable or [],
    }


def test_assignment_respects_city_unavailability_and_one_match_per_round():
    teams = _teams("ABCD")
    referees = {
        "referees": [
            _referee("home-city", "A"),
            _referee("absent", "Elsewhere", unavailable=["2026-08-01"]),
            _referee("available", "Elsewhere"),
        ],
    }
    result = {
        "status": "FEASIBLE",
        "matches": [
            {"round": 1, "date": "2026-08-01", "home": "A", "away": "B"},
            {"round": 1, "date": "2026-08-01", "home": "C", "away": "D"},
        ],
    }

    assigned = assign_referees(result, teams, referees)

    assert assigned["matches"][0]["referee"] == "available"
    assert assigned["matches"][1]["referee"] == "home-city"
    assert len({match["referee"] for match in assigned["matches"]}) == 2


def test_same_team_cannot_repeat_referee_within_five_rounds():
    result = {
        "status": "FEASIBLE",
        "matches": [
            {"round": 1, "home": "A", "away": "B"},
            {"round": 3, "home": "A", "away": "C"},
        ],
    }

    assigned = assign_referees(
        result,
        _teams("ABC"),
        {"referees": [_referee("R1", "Elsewhere"), _referee("R2", "Elsewhere")]},
    )

    assert assigned["matches"][0]["referee"] != assigned["matches"][1]["referee"]
    assert MIN_TEAM_REFEREE_GAP == 5


def test_highest_rated_referee_goes_to_the_most_important_fixture():
    teams = _teams(
        "ABCD",
        C={"championship_fight": True},
        D={"championship_fight": True},
    )
    result = {
        "status": "FEASIBLE",
        "matches": [
            {"round": 1, "home": "A", "away": "B", "attractiveness": 40},
            {"round": 1, "home": "C", "away": "D", "attractiveness": 95},
        ],
    }
    referees = {
        "referees": [
            _referee("top", "Elsewhere", rating=99),
            _referee("standard", "Elsewhere", rating=70),
        ],
    }

    assigned = assign_referees(result, teams, referees)

    assert assigned["matches"][1]["referee"] == "top"


def test_distance_breaks_ties_after_referee_rating():
    teams = _teams("AB")
    teams["teams"][0].update({"lat": 52, "lon": 19})
    result = {
        "status": "FEASIBLE",
        "matches": [{"round": 1, "home": "A", "away": "B"}],
    }
    referees = {
        "referees": [
            _referee("near", "Elsewhere", lat=52, lon=19, rating=80),
            _referee("far", "Elsewhere", lat=52, lon=23, rating=80),
        ],
    }

    assigned = assign_referees(result, teams, referees)

    assert assigned["matches"][0]["referee"] == "near"


def test_assignment_requires_calendar_dates_for_unavailability():
    with pytest.raises(RefereeAssignmentError, match="wymaga dat meczów"):
        assign_referees(
            {
                "status": "FEASIBLE",
                "matches": [{"round": 1, "home": "A", "away": "B"}],
            },
            _teams("AB"),
            {"referees": [_referee("R1", "Elsewhere", unavailable=["2026-08-01"])]},
        )
