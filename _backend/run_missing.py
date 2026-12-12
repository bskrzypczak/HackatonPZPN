"""Runs every API test that the team has not passed yet (the pool is <kind>_p01 .. <kind>_p04).

Put it next to run.py / client.py / solve.py / .env and run:  python run_missing.py
Optional: python run_missing.py K1 K5 L1     (only those kinds)
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
env = {}
for line in (HERE / ".env").read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

KINDS = sys.argv[1:] or ["K1", "K5", "K6", "K7", "K8", "K13", "K14", "K15", "K16", "K17", "K18",
                         "K19", "K20", "L1", "L2", "L4", "L5", "K3", "K4", "K23"]


def status() -> dict:
    req = urllib.request.Request(env["API_URL"] + "/status", headers={"X-API-Key": env["API_KEY"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


st = status()
done = {name for name, t in st["tests"].items() if t.get("passed")}
print(f"points now: {st['points_preview']}, passed tests: {len(done)}")
for kind in KINDS:
    for p in range(1, 5):
        name = f"{kind}_p{p:02d}"
        if name in done:
            continue
        print(f"--- {name}")
        subprocess.run([sys.executable, "run.py", "--kind", kind, "--test", name], cwd=HERE)
        time.sleep(3)  # API limit: 1 request per second
st = status()
print(f"points after: {st['points_preview']}")
for c, v in st["conditions"].items():
    print(f"  {c}: {v['points']}/{v['max_points']} ({v['passed']}/{v['tests']} tests)")