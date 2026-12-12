"""Operator app (K31): add TV picks, recompute the schedule, read the conflict report, see the schedule
and the home/away matrix, export CSV.

    python app.py            ->  http://localhost:8000      (no extra dependencies, same solver as solve.py)
"""
from scheduler import clock  # noqa: F401  (first: starts the process clock)

import json
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from scheduler import clock as _clock
from scheduler.cli import run

PORT = 8000
LOCK = threading.Lock()  # one calculation at a time (CP-SAT uses both cores)
PAGE = (Path(__file__).parent / "app_page.html").read_text(encoding="utf-8")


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
    if n % 2:
        raw["allow_byes"] = True
    raw.setdefault("scored", ["K5"])  # the operator wants as few breaks as possible
    budget = 5.0 if n <= 8 else (10.0 if n <= 16 else 14.0)
    with LOCK, tempfile.TemporaryDirectory() as d:
        out = Path(d) / "result.json"
        _clock.T0 = time.time()
        t0 = time.time()
        run(raw, str(out), budget, mode=mode)
        res = json.loads(out.read_text(encoding="utf-8"))
    res["seconds"] = round(time.time() - t0, 1)
    res["conditions"] = describe_conditions(raw)
    res["legs"] = raw.get("legs", 1)
    res["teams"] = raw["teams"]
    res["mode"] = mode
    return res


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        else:
            self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        if self.path != "/solve":
            return self._send(404, b'{"error":"not found"}')
        try:
            raw = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
            body = json.dumps(solve_request(raw), ensure_ascii=False).encode("utf-8")
            self._send(200, body)
        except Exception as e:  # keep the app alive on bad input
            self._send(400, json.dumps({"status": "INVALID_INPUT", "reason": f"{type(e).__name__}: {e}"}).encode("utf-8"))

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
