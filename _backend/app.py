"""Operator app (K31): add TV picks, recompute the schedule, read the conflict report, see the schedule
and the home/away matrix, export CSV.

    python app.py            ->  http://localhost:8000      (no extra dependencies, same solver as solve.py)
"""
from scheduler import clock  # noqa: F401  (first: starts the process clock)

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from scheduler import clock as _clock
from scheduler.cli import run
from scheduler.pro_data import validate_pro_data
from scheduler.reports import explain_match, export_csv, export_ical

PORT = 8000
LOCK = threading.Lock()  # one calculation at a time (CP-SAT uses both cores)
PAGE = (Path(__file__).parent / "app_page.html").read_text(encoding="utf-8")
PRO_DATA_TYPES = {"teams", "referees", "calendar", "timeslots"}
DATA_DIR = Path(__file__).parent.parent / "data"
PLAN_DIR = Path(os.environ.get("PZPN_PLANS_DIR", Path.home() / ".pzpn" / "plans"))
JOBS_LOCK = threading.RLock()
PLANS_LOCK = threading.Lock()
JOBS = {}


def describe_conditions(raw: dict) -> dict:
    """id -> plain-language description (used in the conflict report)."""
    out = {}
    for p in raw.get("tv_picks", []) + raw.get("new_tv_picks", []):
        a, b = p["teams"]
        host = f", gospodarz: {p['home']}" if p.get("home") else ""
        out[p["id"]] = f"Wybór telewizji: {a} – {b} w kolejce {p['round']}{host}"
    for s in raw.get("security_pairs", []):
        out[s["id"]] = f"Para bezpieczeństwa: {s['teams'][0]} i {s['teams'][1]} nie mogą grać u siebie w tej samej kolejce"
    for z in raw.get("home_forbidden", []):
        out[z["id"]] = f"Zakaz gry u siebie: {z['team']}, kolejki {', '.join(map(str, z['rounds']))}"
    for z in raw.get("home_required", []):
        out[z["id"]] = f"Nakaz gry u siebie: {z['team']}, kolejki {', '.join(map(str, z['rounds']))}"
    for f in raw.get("forbidden_match", []):
        out[f["id"]] = f"Zakazany mecz: {f['teams'][0]} – {f['teams'][1]} w kolejkach {', '.join(map(str, f['rounds']))}"
    for s in raw.get("separated_matches", []):
        (a, b), (c, d) = s["matches"]
        out[s["id"]] = f"Rozdzielone mecze: {a}–{b} i {c}–{d}, odstęp co najmniej {s['min_gap']} kolejek"
    for g in raw.get("security_groups", []):
        out[g["id"]] = f"Grupa bezpieczeństwa: {', '.join(g['teams'])}, najwyżej {g['max_home']} gospodarzy w kolejce"
    return out


def solve_request(raw: dict) -> dict:
    n = len(raw.get("teams", []))
    if n < 2:
        return {"status": "INVALID_INPUT", "reason": "Potrzebne są co najmniej 2 drużyny."}
    raw = dict(raw)
    mode = raw.pop("mode", "basic")
    if mode not in ("basic", "pro"):
        return {"status": "INVALID_INPUT", "reason": "Tryb musi być BASIC albo PRO."}
    if mode == "pro":
        raw["legs"] = 2
    teams_data = raw.pop("teams_data", None)
    timeslots_data = raw.pop("timeslots_data", None)
    calendar = raw.pop("calendar_data", None)
    if calendar is None:
        calendar = raw.pop("calendar", None)
    if mode == "pro" and teams_data is not None:
        errors = validate_pro_data("teams", teams_data)
        if errors:
            return {"status": "INVALID_INPUT", "reason": " ".join(errors)}
    if mode == "pro" and timeslots_data is not None:
        errors = validate_pro_data("timeslots", timeslots_data)
        if errors:
            return {"status": "INVALID_INPUT", "reason": " ".join(errors)}
    if mode == "pro" and calendar is not None:
        errors = validate_pro_data("calendar", calendar)
        if errors:
            return {"status": "INVALID_INPUT", "reason": " ".join(errors)}
    if n % 2:
        raw["allow_byes"] = True
    raw.setdefault("scored", ["K5"])  # the operator wants as few breaks as possible
    budget = 5.0 if n <= 8 else (10.0 if n <= 16 else 14.0)
    with LOCK, tempfile.TemporaryDirectory() as d:
        out = Path(d) / "result.json"
        _clock.T0 = time.time()
        t0 = time.time()
        run(
            raw,
            str(out),
            budget,
            mode=mode,
            teams_data=teams_data,
            calendar_data=calendar,
            timeslots_data=timeslots_data,
        )
        res = json.loads(out.read_text(encoding="utf-8"))
    res["seconds"] = round(time.time() - t0, 1)
    res["conditions"] = describe_conditions(raw)
    res["legs"] = raw.get("legs", 1)
    res["teams"] = raw["teams"]
    res["mode"] = mode
    return res


def validate_data_request(request) -> dict:
    if not isinstance(request, dict) or not isinstance(request.get("files"), dict):
        return {"status": "INVALID_INPUT", "errors": {"_global": ["Żądanie musi zawierać obiekt files."]}}

    files = request["files"]
    if not files:
        return {"status": "INVALID_INPUT", "errors": {"_global": ["Wybierz lub wypełnij co najmniej jeden plik PRO."]}}

    errors = {}
    validated = []
    for kind, content in files.items():
        if kind not in PRO_DATA_TYPES:
            errors[kind] = ["Nieznany typ pliku PRO."]
            continue
        if not isinstance(content, str):
            errors[kind] = ["Zawartość pliku musi być tekstem JSON."]
            continue
        try:
            value = json.loads(content)
        except json.JSONDecodeError as e:
            errors[kind] = [f"Niepoprawny JSON w wierszu {e.lineno}, kolumnie {e.colno}."]
            continue
        file_errors = validate_pro_data(kind, value)
        if file_errors:
            errors[kind] = file_errors
        else:
            validated.append(kind)

    return {
        "status": "INVALID_INPUT" if errors else "VALID",
        "validated": validated,
        "errors": errors,
    }


def api_error(message: str, errors: list | None = None) -> dict:
    return {"message": message, "errors": errors or []}


def _validate_api_files(files) -> list[dict]:
    if not isinstance(files, dict):
        return [{"file": "request", "message": "Żądanie musi być obiektem JSON."}]
    errors = []
    for kind, value in files.items():
        if kind not in PRO_DATA_TYPES:
            errors.append({"file": f"{kind}.json", "message": "Nieznany typ pliku PRO."})
            continue
        for message in validate_pro_data(kind, value):
            errors.append({"file": f"{kind}.json", "message": message})
    return errors


def _prepare_api_job(payload: dict) -> tuple[dict | None, list[dict]]:
    """Validate a frontend job payload and translate it into solver input."""
    errors = []
    if not isinstance(payload, dict):
        return None, [{"file": "request", "message": "Żądanie musi być obiektem JSON."}]

    mode = payload.get("mode")
    if mode not in ("basic", "pro"):
        errors.append({"message": "Tryb musi być równy basic albo pro."})
    input_data = payload.get("input")
    if not isinstance(input_data, dict):
        errors.append({"message": "Pole input musi być obiektem JSON."})
        input_data = {}
    team_names = input_data.get("teams")
    if (
        not isinstance(team_names, list)
        or len(team_names) < 2
        or any(not isinstance(team, str) or not team.strip() for team in team_names)
    ):
        errors.append({"file": "input.json", "path": "teams", "message": "Podaj co najmniej dwie nazwy drużyn."})
        team_names = []
    elif len(set(team_names)) != len(team_names):
        errors.append({"file": "input.json", "path": "teams", "message": "Nazwy drużyn nie mogą się powtarzać."})
    legs = input_data.get("legs", 1)
    if mode == "basic" and (
        not isinstance(legs, int) or isinstance(legs, bool) or legs not in (1, 2)
    ):
        errors.append({"file": "input.json", "path": "legs", "message": "Liczba rund musi wynosić 1 albo 2."})

    options = payload.get("options", {})
    if not isinstance(options, dict):
        errors.append({"message": "Pole options musi być obiektem JSON."})
        options = {}

    data_files = {
        kind: payload.get(kind)
        for kind in PRO_DATA_TYPES
        if payload.get(kind) is not None
    } if mode == "pro" else {}
    if mode == "pro" and data_files.get("teams") is None and payload.get("competition") == "ekstraklasa":
        # bez wgranego teams.json dla Ekstraklasy używamy domyślnych danych klubów (te same co lista drużyn)
        default_teams = json.loads((DATA_DIR / "teams.json").read_text(encoding="utf-8"))
        if set(team_names) <= {team["name"] for team in default_teams["teams"]}:
            data_files["teams"] = default_teams
    errors.extend(_validate_api_files(data_files))

    if mode == "pro" and isinstance(data_files.get("teams"), dict):
        uploaded_names = {
            team.get("name")
            for team in data_files["teams"].get("teams", [])
            if isinstance(team, dict)
        }
        missing = [name for name in team_names if name not in uploaded_names]
        if missing:
            errors.append({
                "file": "teams.json",
                "message": "Brak danych dla drużyn: " + ", ".join(missing) + ".",
            })
    if mode == "pro" and data_files.get("referees") is not None and data_files.get("teams") is None:
        errors.append({
            "file": "referees.json",
            "message": "Przydział sędziów wymaga także pliku teams.json.",
        })

    raw = dict(input_data)
    raw["teams"] = team_names
    if mode == "pro":
        raw["legs"] = 2
        if len(team_names) % 2:
            raw["allow_byes"] = True
        if options.get("from_round") is not None:
            from_round = options.get("from_round")
            previous = options.get("previous_schedule")
            rounds_per_leg = len(team_names) if len(team_names) % 2 else len(team_names) - 1
            if (
                not isinstance(from_round, int)
                or isinstance(from_round, bool)
                or not 2 <= from_round <= 2 * rounds_per_leg
            ):
                errors.append({"path": "options.from_round", "message": "Numer kolejki do przeliczenia jest nieprawidłowy."})
            if not isinstance(previous, list) or any(
                not isinstance(match, dict)
                or not isinstance(match.get("round"), int)
                or not isinstance(match.get("home"), str)
                or not isinstance(match.get("away"), str)
                for match in previous
            ):
                errors.append({"path": "options.previous_schedule", "message": "Poprzedni terminarz musi być listą meczów."})
            if isinstance(from_round, int) and not isinstance(from_round, bool) and isinstance(previous, list):
                raw.update({
                    "mode": "in_season",
                    "played_rounds": from_round - 1,
                    "previous_schedule": previous,
                })
    elif options.get("from_round") is not None:
        errors.append({"path": "options.from_round", "message": "Przeliczanie od kolejki jest dostępne tylko w trybie PRO."})

    if errors:
        return None, errors
    return {
        "raw": raw,
        "mode": mode,
        "teams_data": data_files.get("teams"),
        "referees_data": data_files.get("referees"),
        "calendar_data": data_files.get("calendar"),
        "timeslots_data": data_files.get("timeslots"),
        "from_round": options.get("from_round"),
        "previous_schedule": options.get("previous_schedule"),
    }, []


def _schedule_breaks(matches: list[dict], team_names: list[str]) -> int:
    appearances = {name: {} for name in team_names}
    for match in matches:
        round_number = match.get("round")
        if not isinstance(round_number, int):
            continue
        if match.get("home") in appearances:
            appearances[match["home"]][round_number] = "H"
        if match.get("away") in appearances:
            appearances[match["away"]][round_number] = "A"
    breaks = 0
    for rounds in appearances.values():
        ordered_rounds = sorted(rounds)
        breaks += sum(
            1
            for previous_round, current_round in zip(ordered_rounds, ordered_rounds[1:])
            if current_round == previous_round + 1 and rounds[previous_round] == rounds[current_round]
        )
    return breaks


def _referee_distance_km(referee: dict, team: dict) -> int | None:
    if not all(isinstance(point.get(key), (int, float)) for point in (referee, team) for key in ("lat", "lon")):
        return None
    from math import asin, cos, radians, sin, sqrt

    lat1, lon1 = radians(referee["lat"]), radians(referee["lon"])
    lat2, lon2 = radians(team["lat"]), radians(team["lon"])
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    value = sin(delta_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return round(2 * 6371.0088 * asin(sqrt(min(1.0, value))))


def _serialize_api_result(result: dict, prepared: dict) -> dict:
    """Enrich a successful solver result with API summaries and referee details."""
    if result.get("status") != "FEASIBLE":
        return result

    matches = result.get("matches", [])
    referee_data = prepared.get("referees_data")
    teams_data = prepared.get("teams_data")
    team_lookup = {
        team["name"]: team for team in (teams_data or {}).get("teams", [])
    }
    referee_lookup = {
        referee["id"]: referee for referee in (referee_data or {}).get("referees", [])
    }
    referee_totals = {}
    for match in matches:
        referee_id = match.get("referee")
        if referee_id is None:
            continue
        if isinstance(referee_id, dict):
            referee = referee_id
            referee_id = referee.get("id")
        else:
            referee = referee_lookup.get(referee_id)
        if referee is None:
            raise ValueError(f"Nie znaleziono danych sędziego {referee_id!r} w przesłanym pliku.")
        match["referee"] = {
            "id": referee["id"],
            "name": referee["name"],
            "city": referee["city"],
        }
        totals = referee_totals.setdefault(referee["id"], {
            "id": referee["id"], "name": referee["name"], "city": referee["city"],
            "matches": 0, "travel_km": 0,
        })
        totals["matches"] += 1
        distance = _referee_distance_km(referee, team_lookup.get(match.get("home"), {}))
        if distance is not None:
            totals["travel_km"] += 2 * distance  # dom -> stadion -> dom, jak podróże klubów w raporcie

    rounds = max((match.get("round", 0) for match in matches), default=0)
    summary = {
        "teams": len(prepared["raw"]["teams"]),
        "rounds": rounds,
        "matches": len(matches),
        "breaks": _schedule_breaks(matches, prepared["raw"]["teams"]),
        "changed_matches": None,
    }
    if prepared.get("from_round") is not None:
        previous = {
            (match["round"], match["home"], match["away"])
            for match in prepared["previous_schedule"]
        }
        summary["changed_matches"] = sum(
            1
            for match in matches
            if match.get("round", 0) >= prepared["from_round"]
            and (match.get("round"), match.get("home"), match.get("away")) not in previous
        )
    result["summary"] = {**result.get("summary", {}), **summary}
    result.setdefault("warnings", [])
    result["mode"] = prepared["mode"]
    if referee_data is not None:
        result.setdefault("reports", {})["referees"] = list(referee_totals.values())
    return result


def _job_budget(team_count: int) -> float:
    if team_count <= 8:
        return 7.0
    if team_count % 2 or team_count > 16:
        return 17.0
    return 50.0


def _job_error(result: dict) -> dict:
    status = result.get("status")
    reason = result.get("reason")
    if status == "INFEASIBLE_PROVEN":
        message = "Solver udowodnił, że terminarz nie spełnia podanych warunków."
        errors = [{"message": f"Sprzeczne warunki: {', '.join(result.get('conflict', []))}."}] if result.get("conflict") else []
    elif status == "INVALID_INPUT":
        message = reason or "Dane wejściowe są nieprawidłowe."
        errors = [{"message": message}]
    elif status == "UNKNOWN":
        message = "Solver nie znalazł terminarza w dostępnym limicie czasu."
        errors = [{"message": reason}] if reason else []
    else:
        message = reason or "Generowanie terminarza nie powiodło się."
        errors = [{"message": message}]
    return {"message": message, "errors": errors}


def _read_job_result(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _execute_api_job(job_id: str, prepared: dict) -> None:
    with tempfile.TemporaryDirectory(prefix="pzpn-job-") as directory:
        work = Path(directory)
        input_path = work / "input.json"
        output_path = work / "result.json"
        input_path.write_text(json.dumps(prepared["raw"], ensure_ascii=False), encoding="utf-8")
        args = [sys.executable, str(Path(__file__).with_name("solve.py"))]
        args.extend(["--pro" if prepared["mode"] == "pro" else "--basic", "--input", str(input_path), "--output", str(output_path)])
        for kind in ("teams", "referees", "calendar", "timeslots"):
            value = prepared.get(f"{kind}_data")
            if value is not None:
                data_path = work / f"{kind}.json"
                data_path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
                args.extend([f"--{kind}", str(data_path)])

        while True:
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if job is None or job["status"] == "cancelled":
                    return
            if LOCK.acquire(timeout=0.1):
                break

        try:
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if job is None or job["status"] == "cancelled":
                    return
                job["status"] = "running"
                job["started"] = time.monotonic()
                process = subprocess.Popen(
                    args,
                    cwd=Path(__file__).parent,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                )
                job["process"] = process

            team_count = len(prepared["raw"]["teams"])
            budget = 45.0 if prepared["mode"] == "pro" and team_count >= 16 else _job_budget(team_count)
            while process.poll() is None:
                with JOBS_LOCK:
                    job = JOBS.get(job_id)
                    if job is None or job["status"] == "cancelled":
                        if process.poll() is None:
                            process.terminate()
                        break
                    elapsed = time.monotonic() - job["started"]
                    progress = min(0.95, elapsed / (budget * 1.2))
                    job["progress"] = progress
                    if prepared["mode"] == "basic":
                        job["stage"] = "pairs"
                    elif progress < 0.12:
                        job["stage"] = "calendar"
                    elif progress < 0.78:
                        job["stage"] = "pairs"
                    elif progress < 0.92:
                        job["stage"] = "slots"
                    else:
                        job["stage"] = "referees"
                    partial = _read_job_result(output_path)
                    if partial and partial.get("status") == "FEASIBLE":
                        job["best"] = {"breaks": _schedule_breaks(partial.get("matches", []), prepared["raw"]["teams"])}
                time.sleep(0.1)

            stderr = process.stderr.read() if process.stderr else ""
            return_code = process.wait()
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if job is None or job["status"] == "cancelled":
                    return
                job.pop("process", None)
                result = _read_job_result(output_path)
                if return_code != 0 or result is None:
                    message = stderr.strip() or "Backend solver zakończył się bez poprawnego wyniku."
                    job["status"] = "failed"
                    job["error"] = {"message": message, "errors": [{"message": message}]}
                    return
                if result.get("status") != "FEASIBLE":
                    job["status"] = "failed"
                    job["error"] = _job_error(result)
                    job["result"] = {"status": "failed", "error": job["error"]}
                    return
                try:
                    job["result"] = _serialize_api_result(result, prepared)
                except (KeyError, TypeError, ValueError) as error:
                    message = str(error)
                    job["status"] = "failed"
                    job["error"] = {"message": message, "errors": [{"message": message}]}
                    return
                job["status"] = "done"
                job["progress"] = 1
                job["stage"] = "referees" if prepared["mode"] == "pro" else "pairs"
                summary = job["result"].get("summary", {})
                job["best"] = {"breaks": summary.get("breaks", 0)}
                if summary.get("changed_matches") is not None:
                    job["best"]["changed_matches"] = summary["changed_matches"]
        finally:
            LOCK.release()


def _run_api_job(job_id: str, prepared: dict) -> None:
    try:
        _execute_api_job(job_id, prepared)
    except Exception as error:
        with JOBS_LOCK:
            job = JOBS.get(job_id)
            if job is None or job["status"] == "cancelled":
                return
            process = job.get("process")
            if process and process.poll() is None:
                process.terminate()
                process.wait()
            message = f"Nie udało się uruchomić solvera: {error}"
            job["status"] = "failed"
            job["error"] = {"message": message, "errors": [{"message": message}]}


def _public_job(job: dict) -> dict:
    return {
        key: job[key]
        for key in ("job_id", "status", "stage", "progress", "best", "result", "error")
        if key in job
    }


def _start_api_job(payload: dict) -> tuple[dict | None, list[dict]]:
    prepared, errors = _prepare_api_job(payload)
    if errors:
        return None, errors
    job_id = f"job-{uuid.uuid4().hex}"
    with JOBS_LOCK:
        JOBS[job_id] = {
            "job_id": job_id, "status": "queued", "stage": "calendar",
            "progress": 0, "best": None,
        }
    thread = threading.Thread(target=_run_api_job, args=(job_id, prepared), daemon=True)
    thread.start()
    return {"job_id": job_id}, []


def _plan_summary(plan: dict) -> dict:
    return {
        "id": plan["id"],
        "name": plan["name"],
        "competition": plan["competition"],
        "created_at": plan["created_at"],
        "summary": plan.get("result", {}).get("summary"),
        "season": (plan.get("payload", {}).get("calendar") or {}).get("season"),
    }


def _load_plans() -> list[dict]:
    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    plans = []
    for path in PLAN_DIR.glob("*.json"):
        plan = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(plan, dict):
            raise ValueError(f"Plik planu {path.name} nie zawiera obiektu JSON.")
        plans.append(plan)
    return sorted(plans, key=lambda plan: plan.get("created_at", ""), reverse=True)


def _save_plan(value) -> tuple[dict | None, str | None]:
    if not isinstance(value, dict):
        return None, "Żądanie musi być obiektem JSON."
    name = value.get("name")
    competition = value.get("competition")
    payload = value.get("payload")
    result = value.get("result")
    if not isinstance(name, str) or not name.strip():
        return None, "Nazwa planu jest wymagana."
    if not isinstance(competition, str) or not competition:
        return None, "Pole competition jest wymagane."
    if not isinstance(payload, dict) or not isinstance(result, dict):
        return None, "Pola payload i result muszą być obiektami JSON."
    plan = {
        "id": f"plan-{uuid.uuid4().hex}",
        "name": name.strip(),
        "competition": competition,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "payload": payload,
        "result": result,
    }
    with PLANS_LOCK:
        PLAN_DIR.mkdir(parents=True, exist_ok=True)
        target = PLAN_DIR / f"{plan['id']}.json"
        temporary = PLAN_DIR / f".{plan['id']}.tmp"
        temporary.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, target)
    return plan, None


def _competition_list() -> list[dict]:
    teams = json.loads((DATA_DIR / "teams.json").read_text(encoding="utf-8"))
    calendar = json.loads((DATA_DIR / "calendar.json").read_text(encoding="utf-8"))
    return [
        {
            "id": "ekstraklasa",
            "name": "PKO BP Ekstraklasa",
            "season": calendar["season"]["name"],
            "teams": len(teams["teams"]),
            "legs": 2,
            "default_teams": [team["name"] for team in teams["teams"]],
        },
        {"id": "1liga", "name": "Betclic 1. Liga", "season": "2026/27", "teams": 18, "legs": 2, "default_teams": []},
        {"id": "2liga", "name": "Betclic 2. Liga", "season": "2026/27", "teams": 18, "legs": 2, "default_teams": []},
        {"id": "puchar", "name": "STS Puchar Polski", "season": "2026/27", "teams": None, "legs": 1, "default_teams": []},
        {"id": "nizsze", "name": "Niższe ligi", "season": "2026/27", "teams": None, "legs": 2, "default_teams": []},
    ]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_OPTIONS(self):
        self._send(204, b"")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/api/competitions":
            try:
                body = json.dumps(_competition_list(), ensure_ascii=False).encode("utf-8")
                return self._send(200, body)
            except (OSError, json.JSONDecodeError, KeyError) as error:
                message = f"Nie można wczytać listy rozgrywek: {error}"
                return self._send(500, json.dumps(api_error(message), ensure_ascii=False).encode("utf-8"))
        if path == "/api/plans":
            try:
                body = json.dumps([_plan_summary(plan) for plan in _load_plans()], ensure_ascii=False).encode("utf-8")
                return self._send(200, body)
            except (OSError, json.JSONDecodeError, KeyError, ValueError) as error:
                return self._send(500, json.dumps(api_error(f"Nie można wczytać zapisanych planów: {error}"), ensure_ascii=False).encode("utf-8"))
        plan_match = re.fullmatch(r"/api/plans/([^/]+)", path)
        if plan_match:
            plan_id = unquote(plan_match.group(1))
            try:
                with PLANS_LOCK:
                    plans = _load_plans()
                plan = next((item for item in plans if item.get("id") == plan_id), None)
            except (OSError, json.JSONDecodeError, KeyError, ValueError) as error:
                return self._send(500, json.dumps(api_error(f"Nie można wczytać planu: {error}"), ensure_ascii=False).encode("utf-8"))
            if plan is None:
                return self._send(404, json.dumps(api_error("Nie znaleziono planu."), ensure_ascii=False).encode("utf-8"))
            return self._send(200, json.dumps(plan, ensure_ascii=False).encode("utf-8"))
        job_match = re.fullmatch(r"/api/jobs/([^/]+)", path)
        if job_match:
            job_id = unquote(job_match.group(1))
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                response = _public_job(job) if job else None
            if response is None:
                return self._send(404, json.dumps(api_error("Nie znaleziono zadania."), ensure_ascii=False).encode("utf-8"))
            return self._send(200, json.dumps(response, ensure_ascii=False).encode("utf-8"))
        self._send(404, json.dumps(api_error("Nie znaleziono zasobu."), ensure_ascii=False).encode("utf-8"))

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/api/validate":
            try:
                request = self._read_json()
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
                return self._send(400, json.dumps(api_error(f"Niepoprawny JSON żądania: {error}"), ensure_ascii=False).encode("utf-8"))
            errors = _validate_api_files(request)
            body = json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False).encode("utf-8")
            return self._send(200, body)
        if path == "/api/jobs":
            try:
                request = self._read_json()
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
                return self._send(400, json.dumps(api_error(f"Niepoprawny JSON żądania: {error}"), ensure_ascii=False).encode("utf-8"))
            response, errors = _start_api_job(request)
            if errors:
                return self._send(400, json.dumps(api_error("Dane wejściowe mają błędy.", errors), ensure_ascii=False).encode("utf-8"))
            return self._send(202, json.dumps(response, ensure_ascii=False).encode("utf-8"))
        if path == "/api/plans":
            try:
                request = self._read_json()
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
                return self._send(400, json.dumps(api_error(f"Niepoprawny JSON żądania: {error}"), ensure_ascii=False).encode("utf-8"))
            plan, error = _save_plan(request)
            if error:
                return self._send(400, json.dumps(api_error(error), ensure_ascii=False).encode("utf-8"))
            return self._send(201, json.dumps(_plan_summary(plan), ensure_ascii=False).encode("utf-8"))
        if self.path in ("/export/csv", "/export/ical", "/explain-match"):
            try:
                request = self._read_json()
                if not isinstance(request, dict):
                    raise ValueError("Żądanie musi być obiektem JSON.")
                schedule = request.get("schedule")
                if not isinstance(schedule, dict) or not isinstance(schedule.get("matches"), list):
                    raise ValueError("Żądanie musi zawierać terminarz w polu schedule.")
                if self.path == "/export/csv":
                    content = export_csv(schedule, request.get("team"))
                    body = content.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="terminarz.csv"')
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path == "/export/ical":
                    team = request.get("team")
                    if not isinstance(team, str) or not team:
                        raise ValueError("Eksport iCal wymaga nazwy drużyny w polu team.")
                    body = export_ical(schedule, team).encode("utf-8")
                    filename = re.sub(r"[^A-Za-z0-9._-]+", "-", team).strip("-") or "klub"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/calendar; charset=utf-8")
                    self.send_header("Content-Disposition", f'attachment; filename="{filename}.ics"')
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                result = explain_match(
                    schedule,
                    request.get("round"),
                    request.get("home"),
                    request.get("away"),
                    request=request.get("constraints"),
                    teams_data=request.get("teams_data"),
                    calendar_data=request.get("calendar_data"),
                    timeslots_data=request.get("timeslots_data"),
                )
                body = json.dumps(result, ensure_ascii=False).encode("utf-8")
                return self._send(200, body)
            except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
                body = json.dumps(
                    {"status": "INVALID_INPUT", "reason": str(error)},
                    ensure_ascii=False,
                ).encode("utf-8")
                return self._send(400, body)
        if path == "/validate-data":
            try:
                request = self._read_json()
            except (UnicodeDecodeError, json.JSONDecodeError) as e:
                message = f"Niepoprawny JSON żądania: {e}"
                body = json.dumps({"status": "INVALID_INPUT", "errors": {"_global": [message]}}, ensure_ascii=False).encode("utf-8")
                return self._send(400, body)
            body = json.dumps(validate_data_request(request), ensure_ascii=False).encode("utf-8")
            return self._send(200, body)
        if path != "/solve":
            return self._send(404, b'{"error":"not found"}')
        try:
            raw = self._read_json()
            body = json.dumps(solve_request(raw), ensure_ascii=False).encode("utf-8")
            self._send(200, body)
        except Exception as e:  # keep the app alive on bad input
            self._send(400, json.dumps({"status": "INVALID_INPUT", "reason": f"{type(e).__name__}: {e}"}).encode("utf-8"))

    def do_DELETE(self):
        path = urlsplit(self.path).path
        job_match = re.fullmatch(r"/api/jobs/([^/]+)", path)
        if job_match:
            job_id = unquote(job_match.group(1))
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if job is None:
                    return self._send(404, json.dumps(api_error("Nie znaleziono zadania."), ensure_ascii=False).encode("utf-8"))
                process = job.get("process")
                if job["status"] not in ("done", "failed", "cancelled"):
                    job["status"] = "cancelled"
            if process and process.poll() is None:
                try:
                    process.terminate()
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                except OSError:
                    if process.poll() is None:
                        message = "Nie udało się zatrzymać procesu solvera."
                        return self._send(500, json.dumps(api_error(message), ensure_ascii=False).encode("utf-8"))
            return self._send(200, b'{"ok":true}')
        plan_match = re.fullmatch(r"/api/plans/([^/]+)", path)
        if plan_match:
            plan_id = unquote(plan_match.group(1))
            if not re.fullmatch(r"plan-[a-f0-9]{32}", plan_id):
                return self._send(404, json.dumps(api_error("Nie znaleziono planu."), ensure_ascii=False).encode("utf-8"))
            with PLANS_LOCK:
                target = PLAN_DIR / f"{plan_id}.json"
                if not target.is_file():
                    return self._send(404, json.dumps(api_error("Nie znaleziono planu."), ensure_ascii=False).encode("utf-8"))
                target.unlink()
            return self._send(200, b'{"ok":true}')
        self._send(404, json.dumps(api_error("Nie znaleziono zasobu."), ensure_ascii=False).encode("utf-8"))

    def log_message(self, *a):
        pass


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Aplikacja dla operatora: http://localhost:{PORT}  (Ctrl+C kończy)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
