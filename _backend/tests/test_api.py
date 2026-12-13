"""HTTP integration tests for the React planner API."""
import http.client
import io
import json
import threading
from pathlib import Path

import app
from conftest import base


def api_request(server, method, path, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=15)
    encoded = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    connection.request(
        method,
        path,
        body=encoded,
        headers={"Content-Type": "application/json"} if encoded is not None else {},
    )
    response = connection.getresponse()
    result = json.loads(response.read()) if response.length else None
    headers = dict(response.getheaders())
    status = response.status
    connection.close()
    return status, result, headers


def running_server():
    server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def stop_server(server, thread):
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()


def test_competitions_and_file_validation_endpoints():
    server, thread = running_server()
    try:
        status, competitions, headers = api_request(server, "GET", "/api/competitions")
        assert status == 200
        assert headers["Access-Control-Allow-Origin"] == "*"
        status, _, headers = api_request(server, "OPTIONS", "/api/jobs")
        assert status == 204
        assert headers["Access-Control-Allow-Methods"] == "GET, POST, DELETE, OPTIONS"
        ekstraklasa = next(item for item in competitions if item["id"] == "ekstraklasa")
        assert ekstraklasa["default_teams"][0] == "Cracovia"
        assert len(ekstraklasa["default_teams"]) == 18

        teams_file = json.loads((Path(app.__file__).parent.parent / "data" / "teams.json").read_text(encoding="utf-8"))
        status, validation, _ = api_request(
            server, "POST", "/api/validate", {"teams": teams_file}
        )
        assert status == 200 and validation == {"ok": True, "errors": []}

        status, validation, _ = api_request(
            server, "POST", "/api/validate", {"timeslots": {"slots": []}}
        )
        assert status == 200
        assert validation["ok"] is False
        assert validation["errors"][0]["file"] == "timeslots.json"
        assert validation["errors"][0]["message"]
    finally:
        stop_server(server, thread)


def test_jobs_run_solver_and_return_contract_result():
    server, thread = running_server()
    try:
        status, started, _ = api_request(
            server,
            "POST",
            "/api/jobs",
            {"mode": "basic", "competition": "ekstraklasa", "input": base(8), "options": {}},
        )
        assert status == 202
        assert started["job_id"].startswith("job-")

        deadline = threading.Event()
        job = None
        for _ in range(120):
            status, job, _ = api_request(server, "GET", f"/api/jobs/{started['job_id']}")
            assert status == 200
            if job["status"] in {"done", "failed", "cancelled"}:
                break
            deadline.wait(0.1)

        assert job["status"] == "done", job
        assert job["progress"] == 1
        assert job["result"]["status"] == "FEASIBLE"
        assert job["result"]["mode"] == "basic"
        assert len(job["result"]["matches"]) == 28
        assert job["result"]["summary"]["matches"] == 28
    finally:
        stop_server(server, thread)


def test_pro_job_serializes_assigned_referees():
    teams = {
        "teams": [
            {
                "name": name, "city": f"Miasto {name}", "lat": 50 + index, "lon": 18 + index,
                "stadium": f"Stadion {name}", "capacity": 1000, "floodlights": True,
            }
            for index, name in enumerate(("A", "B", "C", "D"))
        ]
    }
    referees = {
        "referees": [
            {
                "id": f"R{index}", "name": f"Sędzia {index}", "city": f"Miasto X{index}",
                "lat": 54 + index, "lon": 20 + index, "rating": 80, "unavailable": [],
            }
            for index in range(12)
        ]
    }
    server, thread = running_server()
    try:
        status, started, _ = api_request(
            server,
            "POST",
            "/api/jobs",
            {
                "mode": "pro",
                "competition": "ekstraklasa",
                "input": {"teams": ["A", "B", "C", "D"], "legs": 2, "scored": []},
                "teams": teams,
                "referees": referees,
                "calendar": None,
                "timeslots": {
                    "slots": [
                        {"day": "sat", "time": "17:30", "value": 2},
                        {"day": "sun", "time": "17:30", "value": 3},
                    ],
                    "winter_months": [],
                    "tv_top_min_per_team": 0,
                    "tv_top_max_per_team": 6,
                },
                "options": {},
            },
        )
        assert status == 202
        job = None
        for _ in range(160):
            status, job, _ = api_request(server, "GET", f"/api/jobs/{started['job_id']}")
            assert status == 200
            if job["status"] in {"done", "failed", "cancelled"}:
                break
            threading.Event().wait(0.1)

        assert job["status"] == "done", job.get("error", job)
        result = job["result"]
        assert len(result["matches"]) == 12
        assert all(isinstance(match["referee"], dict) for match in result["matches"])
        assert all({"id", "name", "city"} <= set(match["referee"]) for match in result["matches"])
        assert sum(item["matches"] for item in result["reports"]["referees"]) == 12
    finally:
        stop_server(server, thread)


def test_invalid_job_request_returns_frontend_error_shape():
    server, thread = running_server()
    try:
        status, error, _ = api_request(
            server, "POST", "/api/jobs", {"mode": "basic", "input": {"teams": ["A"]}}
        )
        assert status == 400
        assert error["message"]
        assert error["errors"][0]["file"] == "input.json"
        assert error["errors"][0]["path"] == "teams"
    finally:
        stop_server(server, thread)


def test_in_season_payload_maps_to_solver_k23_fields():
    previous = [
        {"round": 1, "home": "A", "away": "B", "referee": {"id": "R1"}},
        {"round": 1, "home": "C", "away": "D"},
    ]
    prepared, errors = app._prepare_api_job({
        "mode": "pro",
        "input": {"teams": ["A", "B", "C", "D"], "legs": 2},
        "options": {"from_round": 3, "previous_schedule": previous},
    })

    assert errors == []
    assert prepared["raw"]["mode"] == "in_season"
    assert prepared["raw"]["played_rounds"] == 2
    assert prepared["raw"]["previous_schedule"] == previous


def test_in_season_payload_rejects_non_list_previous_schedule():
    prepared, errors = app._prepare_api_job({
        "mode": "pro",
        "input": {"teams": ["A", "B", "C", "D"], "legs": 2},
        "options": {"from_round": 3, "previous_schedule": None},
    })

    assert prepared is None
    assert errors == [{
        "path": "options.previous_schedule",
        "message": "Poprzedni terminarz musi być listą meczów.",
    }]


def test_delete_cancels_a_running_job(monkeypatch):
    processes = []

    class Process:
        def __init__(self, *_args, **_kwargs):
            self.returncode = None
            self.stderr = io.StringIO("")
            processes.append(self)

        def poll(self):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def wait(self, timeout=None):
            return self.returncode

        def kill(self):
            self.returncode = -9

    monkeypatch.setattr(app.subprocess, "Popen", Process)
    server, thread = running_server()
    try:
        status, started, _ = api_request(
            server,
            "POST",
            "/api/jobs",
            {"mode": "basic", "input": base(8), "options": {}},
        )
        assert status == 202
        for _ in range(50):
            status, job, _ = api_request(server, "GET", f"/api/jobs/{started['job_id']}")
            assert status == 200
            if job["status"] == "running":
                break
            threading.Event().wait(0.02)
        assert job["status"] == "running"
        status, _, _ = api_request(server, "DELETE", f"/api/jobs/{started['job_id']}")
        assert status == 200
        assert processes and processes[0].poll() is not None
        status, job, _ = api_request(server, "GET", f"/api/jobs/{started['job_id']}")
        assert status == 200
        assert job["status"] == "cancelled"
    finally:
        stop_server(server, thread)


def test_plans_can_be_saved_loaded_listed_and_deleted(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "PLAN_DIR", tmp_path)
    server, thread = running_server()
    payload = {"competition": "ekstraklasa", "calendar": {"season": {"name": "2026/27"}}}
    result = {"status": "FEASIBLE", "matches": [], "summary": {"teams": 2, "rounds": 1}}
    try:
        status, summary, _ = api_request(
            server,
            "POST",
            "/api/plans",
            {"name": "Test plan", "competition": "ekstraklasa", "payload": payload, "result": result},
        )
        assert status == 201
        assert summary["summary"] == result["summary"]
        assert summary["season"] == payload["calendar"]["season"]

        status, plan, _ = api_request(server, "GET", f"/api/plans/{summary['id']}")
        assert status == 200
        assert plan["payload"] == payload
        assert plan["result"] == result
        status, plans, _ = api_request(server, "GET", "/api/plans")
        assert status == 200
        assert [item["id"] for item in plans] == [summary["id"]]

        status, deleted, _ = api_request(server, "DELETE", f"/api/plans/{summary['id']}")
        assert status == 200 and deleted["ok"] is True
        status, plans, _ = api_request(server, "GET", "/api/plans")
        assert status == 200 and plans == []
    finally:
        stop_server(server, thread)


def test_result_serialization_expands_referee_and_adds_report():
    teams = {
        "teams": [
            {"name": "A", "city": "A", "lat": 52, "lon": 20},
            {"name": "B", "city": "B", "lat": 53, "lon": 21},
        ]
    }
    referees = {
        "referees": [
            {"id": "R1", "name": "Jan Nowak", "city": "C", "lat": 52, "lon": 20}
        ]
    }
    result = {
        "status": "FEASIBLE",
        "matches": [{"round": 1, "home": "A", "away": "B", "referee": "R1"}],
    }

    serialized = app._serialize_api_result(result, {
        "raw": {"teams": ["A", "B"]},
        "mode": "pro",
        "teams_data": teams,
        "referees_data": referees,
    })

    assert serialized["matches"][0]["referee"] == {
        "id": "R1", "name": "Jan Nowak", "city": "C"
    }
    assert serialized["summary"]["matches"] == 1
    assert serialized["reports"]["referees"] == [
        {"id": "R1", "name": "Jan Nowak", "city": "C", "matches": 1, "travel_km": 0}
    ]
