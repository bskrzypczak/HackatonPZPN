import http.client
import json
import threading

import app
import pytest
from scheduler.reports import build_reports, explain_match, export_csv, export_ical


def _teams():
    return {
        "teams": [
            {"name": name, "lat": 52 + index, "lon": 19, "power_rating": 50}
            for index, name in enumerate(("A", "B", "C", "D"))
        ],
        "attractiveness": {"hit_threshold": 70},
    }


def _schedule():
    return {
        "teams": ["A", "B", "C", "D"],
        "matches": [
            {
                "round": 1, "home": "A", "away": "B", "date": "2026-08-01",
                "day": "sat", "time": "17:30", "slot": "sat 17:30",
                "slot_value": 3, "attractiveness": 71,
            },
            {
                "round": 1, "home": "C", "away": "D", "date": "2026-08-01",
                "day": "sat", "time": "14:00", "slot": "sat 14:00",
                "slot_value": 1, "attractiveness": 70,
            },
            {
                "round": 2, "home": "A", "away": "C", "date": "2026-08-08",
                "day": "sat", "time": "17:30", "slot": "sat 17:30",
                "slot_value": 3, "attractiveness": 80,
            },
            {
                "round": 2, "home": "D", "away": "B", "date": "2026-08-08",
                "day": "sat", "time": "14:00", "slot": "sat 14:00",
                "slot_value": 1, "attractiveness": 60,
            },
        ],
    }


def test_fairness_report_counts_patterns_breaks_tv_and_round_trip_travel():
    report = build_reports(_schedule(), _teams())
    by_team = {entry["team"]: entry for entry in report["teams"]}

    assert by_team["A"]["home_away_pattern"] == "HH"
    assert by_team["A"]["breaks"] == 1
    assert by_team["A"]["top_slot_matches"] == 2
    assert by_team["B"]["home_away_pattern"] == "AA"
    assert by_team["B"]["breaks"] == 1
    assert by_team["B"]["travel_km"] > 0
    assert by_team["B"]["travel_complete"] is True
    assert report["hits_by_round"] == [
        {"round": 1, "hits": 1},
        {"round": 2, "hits": 1},
    ]


def test_missing_coordinates_are_reported_as_incomplete_travel():
    teams = _teams()
    teams["teams"][1].pop("lat")
    report = build_reports(_schedule(), teams)
    team_b = next(entry for entry in report["teams"] if entry["team"] == "B")

    assert team_b["travel_km"] is None
    assert team_b["travel_complete"] is False


def test_explanation_lists_relevant_rules_without_claiming_single_cause():
    result = explain_match(
        _schedule(),
        1,
        "A",
        "B",
        request={"tv_picks": [{"id": "TV1", "round": 1, "teams": ["A", "B"]}]},
    )

    rules = {item["rule"] for item in result["reasons"]}
    assert {"terminarz", "kalendarz", "slot", "wybor-tv", "atrakcyjnosc"} <= rules
    assert "nie dowodzi" in result["note"]
    with pytest.raises(ValueError, match="Nie znaleziono meczu"):
        explain_match(_schedule(), 9, "A", "B")


def test_csv_exports_schedule_or_one_club():
    schedule = _schedule()

    csv_text = export_csv(schedule)
    assert "round,date,time,home,away,slot,attractiveness,referee" in csv_text
    assert "A,B" in csv_text
    assert len(export_csv(schedule, "A").splitlines()) == 3
    with pytest.raises(ValueError, match="Brak meczów"):
        export_csv(schedule, "missing")


def test_ical_exports_only_selected_club_matches_as_local_events():
    content = export_ical(_schedule(), "A")

    assert content.startswith("BEGIN:VCALENDAR\r\n")
    assert content.count("BEGIN:VEVENT") == 2
    assert "DTSTART:20260801T173000" in content
    assert "SUMMARY:A – B" in content
    with pytest.raises(ValueError, match="wymaga dat"):
        export_ical({"matches": [{"round": 1, "home": "A", "away": "B"}]}, "A")


def test_export_and_explanation_http_endpoints():
    server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        payload = json.dumps({"schedule": _schedule(), "team": "A"})
        connection.request("POST", "/export/ical", payload, {"Content-Type": "application/json"})
        response = connection.getresponse()
        body = response.read().decode("utf-8")
        assert response.status == 200
        assert response.getheader("Content-Type").startswith("text/calendar")
        assert "BEGIN:VEVENT" in body
        connection.close()

        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        payload = json.dumps({"schedule": _schedule()})
        connection.request("POST", "/export/csv", payload, {"Content-Type": "application/json"})
        response = connection.getresponse()
        body = response.read().decode("utf-8")
        assert response.status == 200
        assert response.getheader("Content-Type").startswith("text/csv")
        assert "round,date,time,home,away,slot,attractiveness,referee" in body
        connection.close()

        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        payload = json.dumps({
            "schedule": _schedule(),
            "round": 1,
            "home": "A",
            "away": "B",
        })
        connection.request("POST", "/explain-match", payload, {"Content-Type": "application/json"})
        response = connection.getresponse()
        result = json.loads(response.read())
        assert response.status == 200
        assert result["match"]["slot"] == "sat 17:30"
        connection.close()
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
