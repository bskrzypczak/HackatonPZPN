from scheduler.pro_data import validate_pro_data


def test_team_validation_catches_duplicate_names_and_invalid_coordinates():
    data = {
        "teams": [
            {"name": "Lech", "city": "Poznań", "lat": 92, "lon": 16, "stadium": "A", "capacity": 1, "floodlights": True},
            {"name": "Lech", "city": "Poznań", "lat": 52, "lon": 16, "stadium": "B", "capacity": 1, "floodlights": True},
        ],
    }

    errors = validate_pro_data("teams", data)

    assert any("teams[0].lat" in error for error in errors)
    assert any("powtarza nazwę drużyny" in error for error in errors)


def test_referee_and_calendar_validation_reject_invalid_dates():
    referee_errors = validate_pro_data("referees", {
        "referees": [{
            "id": "R01", "name": "Anna", "city": "Płock", "lat": 52, "lon": 19,
            "rating": 110, "unavailable": ["2026-02-30"],
        }],
    })
    calendar_errors = validate_pro_data("calendar", {
        "season": {"name": "2026/27", "start": "2027-06-01", "end": "2026-07-01", "rounds": 34},
    })

    assert any("rating" in error for error in referee_errors)
    assert any("unavailable[0]" in error for error in referee_errors)
    assert any("nie może być później" in error for error in calendar_errors)


def test_referee_validation_checks_season_caps_and_rest_window():
    errors = validate_pro_data("referees", {
        "referee_rest_window": 3,
        "referee_max_in_window": 4,
        "referees": [{
            "id": "R01", "name": "Anna", "city": "Płock", "lat": 52, "lon": 19,
            "rating": 80, "max_matches": 0, "unavailable": [],
        }],
    })

    assert any("referee_max_in_window" in error for error in errors)
    assert any("max_matches" in error for error in errors)


def test_calendar_validation_requires_city_for_no_home_events():
    errors = validate_pro_data("calendar", {
        "season": {"name": "2026/27", "start": "2026-07-24", "end": "2027-05-23", "rounds": 34},
        "local_events": [{
            "date": "2027-04-10", "wish": "no_home", "name": "Koncert",
        }],
    })

    assert any("city jest wymagane" in error for error in errors)


def test_calendar_validation_checks_foreign_match_fields():
    errors = validate_pro_data("calendar", {
        "season": {"name": "2026/27", "start": "2026-07-24", "end": "2027-05-23", "rounds": 34},
        "foreign_matches": [{
            "competition": "La Liga",
            "home": "Barcelona",
            "away": "Barcelona",
            "date": "2026-02-30",
            "time": "25:00",
            "confirmed": "tak",
        }],
    })

    assert any("foreign_matches[0].date" in error for error in errors)
    assert any("foreign_matches[0].time" in error for error in errors)
    assert any("foreign_matches[0].confirmed" in error for error in errors)
    assert any("home i foreign_matches[0].away" in error for error in errors)


def test_timeslot_validation_rejects_duplicate_and_unknown_day():
    errors = validate_pro_data("timeslots", {
        "slots": [
            {"day": "thu", "time": "17:30", "value": 3},
            {"day": "thu", "time": "17:30", "value": 2},
        ],
        "winter_months": [[]],
    })

    assert any("day musi być jednym z" in error for error in errors)
    assert any("powtarza slot" in error for error in errors)
    assert any("winter_months[0]" in error for error in errors)


def test_timeslot_validation_rejects_inverted_tv_fairness_bounds():
    errors = validate_pro_data("timeslots", {
        "slots": [{"day": "sat", "time": "17:30", "value": 3}],
        "tv_top_min_per_team": 10,
        "tv_top_max_per_team": 5,
    })

    assert any("nie może być większe" in error for error in errors)


def test_team_validation_checks_attractiveness_objective_configuration():
    errors = validate_pro_data("teams", {
        "teams": [{
            "name": "Lech", "city": "Poznań", "lat": 52, "lon": 16,
            "stadium": "Stadion", "capacity": 1000, "floodlights": True,
        }],
        "attractiveness": {
            "weights": {"power_rating": 0},
            "hit_threshold": 101,
            "stakes_rounds": 2,
            "break_slack": 3,
        },
    })

    assert any("dodatnią wagę" in error for error in errors)
    assert any("hit_threshold" in error for error in errors)
    assert any("stakes_rounds" in error for error in errors)
    assert any("break_slack" in error for error in errors)


def test_team_validation_checks_calm_round_configuration():
    errors = validate_pro_data("teams", {
        "teams": [{
            "name": "Lech", "city": "Poznań", "lat": 52, "lon": 16,
            "stadium": "Stadion", "capacity": 1000, "floodlights": True,
        }],
        "attractiveness": {"calm_rounds": 6, "calm_max_hits": -1},
    })

    assert any("calm_rounds" in error for error in errors)
    assert any("calm_max_hits" in error for error in errors)
