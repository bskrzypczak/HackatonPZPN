import json
import time

from scheduler import clock
from scheduler.cli import main, run


def _write_pro_data(tmp_path):
    documents = {
        "teams": {
            "teams": [{
                "name": "Lech", "city": "Poznań", "lat": 52.4, "lon": 16.9,
                "stadium": "Stadion", "capacity": 1000, "floodlights": True,
                "power_rating": 70,
            }],
            "derbies": [],
            "shared_stadiums": [],
            "wishes": [],
        },
        "referees": {
            "referees": [{
                "id": "R01", "name": "Anna Nowak", "city": "Płock",
                "lat": 52.5, "lon": 19.7, "rating": 90, "unavailable": [],
            }],
        },
        "calendar": {
            "season": {"name": "2026/27", "start": "2026-07-24", "end": "2027-05-23", "rounds": 34},
            "midweek_allowed": False,
            "blocked": [],
            "national_team_windows": [],
            "european_dates": [],
            "public_holidays": [],
            "local_events": [],
        },
        "timeslots": {
            "slots": [{"day": "sat", "time": "17:30", "value": 3}],
            "winter_months": [11, 12, 1, 2, 3],
        },
    }
    paths = {}
    for kind, document in documents.items():
        path = tmp_path / f"{kind}.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        paths[kind] = path
    return paths


def test_basic_and_pro_cli_modes(tmp_path):
    source = tmp_path / "input.json"
    basic_out = tmp_path / "basic.json"
    pro_out = tmp_path / "pro.json"
    teams_path = _write_pro_data(tmp_path)["teams"]
    source.write_text(json.dumps({
        "schema_version": "1.0",
        "teams": ["A", "B", "C", "D"],
        "legs": 1,
    }), encoding="utf-8")

    assert main([
        "--basic", "--input", str(source), "--output", str(basic_out),
        "--time-limit", "10", "--teams", str(teams_path),
    ]) == 0
    basic = json.loads(basic_out.read_text(encoding="utf-8"))
    assert basic["status"] == "FEASIBLE"
    assert max(m["round"] for m in basic["matches"]) == 3

    assert main([
        "--pro", "--input", str(source), "--output", str(pro_out), "--time-limit", "10",
        "--teams", str(teams_path),
    ]) == 0
    pro = json.loads(pro_out.read_text(encoding="utf-8"))
    assert pro["status"] == "FEASIBLE"
    assert max(m["round"] for m in pro["matches"]) == 6
    assert len(pro["matches"]) == 12
    assert all("attractiveness" in match for match in pro["matches"])


def test_pro_cli_assigns_referees_from_referee_file(tmp_path):
    source = tmp_path / "input.json"
    output = tmp_path / "output.json"
    teams = {
        "teams": [{
            "name": name,
            "city": name,
            "lat": 52 + index * 0.1,
            "lon": 19 + index * 0.1,
            "stadium": "Stadion",
            "capacity": 1000,
            "floodlights": True,
            "power_rating": 50,
        } for index, name in enumerate("ABCD")],
        "derbies": [],
        "shared_stadiums": [],
        "wishes": [],
    }
    referees = {"referees": [
        {
            "id": f"R{index}",
            "name": f"Referee {index}",
            "city": f"City {index}",
            "lat": 54,
            "lon": 20,
            "rating": 80 - index,
            "unavailable": [],
        }
        for index in range(1, 9)
    ]}
    teams_path = tmp_path / "teams.json"
    referees_path = tmp_path / "referees.json"
    teams_path.write_text(json.dumps(teams), encoding="utf-8")
    referees_path.write_text(json.dumps(referees), encoding="utf-8")
    source.write_text(json.dumps({"teams": list("ABCD")}), encoding="utf-8")

    assert main([
        "--pro", "--input", str(source), "--output", str(output), "--time-limit", "10",
        "--teams", str(teams_path), "--referees", str(referees_path),
    ]) == 0

    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["status"] == "FEASIBLE", result
    assert all(match.get("referee") in {ref["id"] for ref in referees["referees"]}
               for match in result["matches"])


def test_validate_pro_data_cli_accepts_all_four_files(tmp_path, capsys):
    paths = _write_pro_data(tmp_path)
    args = ["--validate-data"]
    for kind, path in paths.items():
        args.extend([f"--{kind}", str(path)])

    assert main(args) == 0
    assert "Poprawne pliki PRO" in capsys.readouterr().out


def test_validate_pro_data_cli_reports_polish_error_and_nonzero_status(tmp_path, capsys):
    paths = _write_pro_data(tmp_path)
    document = json.loads(paths["timeslots"].read_text(encoding="utf-8"))
    document["slots"][0]["time"] = "25:90"
    paths["timeslots"].write_text(json.dumps(document), encoding="utf-8")

    assert main(["--validate-data", "--timeslots", str(paths["timeslots"])]) == 2
    error = capsys.readouterr().err
    assert "slots[0].time" in error
    assert "GG:MM" in error


def test_pro_cli_applies_calendar_dates_to_matches(tmp_path):
    paths = _write_pro_data(tmp_path)
    calendar = json.loads(paths["calendar"].read_text(encoding="utf-8"))
    calendar["season"]["start"] = "2026-08-01"
    calendar["season"]["end"] = "2026-09-07"
    calendar["blocked"] = []
    calendar["midweek_allowed"] = False
    paths["calendar"].write_text(json.dumps(calendar), encoding="utf-8")

    source = tmp_path / "input.json"
    output = tmp_path / "output.json"
    source.write_text(json.dumps({
        "teams": ["A", "B", "C", "D"],
        "legs": 1,
    }), encoding="utf-8")

    assert main([
        "--pro",
        "--input", str(source),
        "--output", str(output),
        "--calendar", str(paths["calendar"]),
        "--time-limit", "10",
    ]) == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["status"] == "FEASIBLE"
    assert all("date" in match for match in result["matches"])


def test_pro_run_reports_insufficient_slots(tmp_path):
    output = tmp_path / "shortage.json"
    clock.T0 = time.time()
    run(
        {"teams": ["A", "B", "C", "D"]},
        str(output),
        budget=5,
        mode="pro",
        timeslots_data={
            "slots": [{"day": "sat", "time": "17:30", "value": 3}],
            "winter_months": [],
            "tv_top_min_per_team": 0,
            "tv_top_max_per_team": 6,
        },
    )

    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["status"] == "INVALID_INPUT"
    assert "Za mało slotów" in result["reason"]
    assert "kolejka" in result["reason"]
