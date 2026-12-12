"""Operator app: condition descriptions and the solve endpoint logic (no HTTP server needed)."""
import http.client
import json
import threading

import app
from conftest import base


def test_descriptions_are_human_readable():
    raw = base(8, tv_picks=[{"id": "TV1", "round": 3, "teams": ["Legia", "Wisla"], "home": "Wisla"}],
               security_pairs=[{"id": "B1", "teams": ["Legia", "Polonia"]}])
    d = app.describe_conditions(raw)
    assert "Legia – Wisla w kolejce 3" in d["TV1"] and "gospodarz: Wisla" in d["TV1"]
    assert "nie mogą grać u siebie" in d["B1"]


def test_solve_request_feasible_and_conflict():
    ok = app.solve_request(base(8))
    assert ok["status"] == "FEASIBLE" and len(ok["matches"]) == 28
    bad = app.solve_request(base(8, tv_picks=[{"id": "A", "round": 1, "teams": ["Legia", "Wisla"]},
                                              {"id": "B", "round": 1, "teams": ["Legia", "Lech"]}]))
    assert bad["status"] == "INFEASIBLE_PROVEN" and set(bad["conflict"]) == {"A", "B"}
    assert set(bad["conditions"]) == {"A", "B"}


def test_odd_league_is_accepted_by_the_app():
    assert app.solve_request(base(9))["status"] == "FEASIBLE"


def test_basic_and_pro_modes():
    basic = app.solve_request(base(8, legs=1))
    assert basic["mode"] == "basic"
    assert basic["legs"] == 1

    pro = app.solve_request(base(8, legs=1, mode="pro"))
    assert pro["mode"] == "pro"
    assert pro["legs"] == 2
    assert len(pro["matches"]) == 56
    autumn = {(m["home"], m["away"]) for m in pro["matches"] if m["round"] <= 7}
    spring = {(m["home"], m["away"]) for m in pro["matches"] if m["round"] > 7}
    assert all((away, home) in spring for home, away in autumn)


def test_pro_api_uses_uploaded_team_data_without_touching_ui_contract():
    teams_data = {
        "teams": [
            {
                "name": name, "city": name, "lat": 52, "lon": 20, "stadium": f"{name} stadium",
                "capacity": 1000, "floodlights": True, "power_rating": 60,
                "attendance_2026_27_so_far": 700, "stadium_fill": 0.7, "tv_viewers": 10000,
            }
            for name in ("A", "B", "C", "D")
        ],
        "derbies": [["A", "B"]],
    }

    result = app.solve_request({"teams": ["A", "B", "C", "D"], "mode": "pro", "teams_data": teams_data})

    assert result["status"] == "FEASIBLE", result
    assert len(result["matches"]) == 12
    assert all("attractiveness" in match for match in result["matches"])
    assert all("slot" in match and "time" in match for match in result["matches"])
    assert len(result["reports"]["teams"]) == 4
    assert len(result["reports"]["hits_by_round"]) == 6


def test_validate_data_endpoint_accepts_pro_json_without_schema_version():
    server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        content = json.dumps({
            "teams": [{
                "name": "Lech", "city": "Poznań", "lat": 52.4, "lon": 16.9,
                "stadium": "Stadion", "capacity": 1000, "floodlights": True,
            }],
        })
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request(
            "POST",
            "/validate-data",
            body=json.dumps({"files": {"teams": content}}),
            headers={"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        result = json.loads(response.read())
        connection.close()

        assert response.status == 200
        assert result["status"] == "VALID"
        assert result["validated"] == ["teams"]
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def test_validate_data_request_returns_file_specific_polish_errors():
    result = app.validate_data_request({
        "files": {
            "timeslots": json.dumps({"slots": [{"day": "fri", "time": "25:00", "value": 2}]}),
        },
    })

    assert result["status"] == "INVALID_INPUT"
    assert any("GG:MM" in message for message in result["errors"]["timeslots"])
