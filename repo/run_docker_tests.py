"""All public tests inside the Docker image, in jury conditions (2 cores, 1 GB, no network, read-only,
UID 10000), timed as a whole process and checked with the jury validator.

    docker build --no-cache -t pzpn-scheduler .
    python run_docker_tests.py            (all public tests, ~6 min)
    python run_docker_tests.py L5 K23     (only those folders)
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from validator.core import validate

ROOT = Path(__file__).resolve().parent
TESTS = ROOT / "public_tests"
only = sys.argv[1:]


def limit_for(name, data):
    if len(data["teams"]) <= 8:
        return 10
    if name.split("_")[0] in ("K3", "K4", "K23"):
        return 20
    return 60


bad = 0
total = 0
out_dir = Path(tempfile.mkdtemp(prefix="pzpn_out_"))
out_dir.chmod(0o777)  # the container runs as UID 10000
for inp in sorted(TESTS.glob("*/*.input.json")):
    folder = inp.parent.name
    if only and folder not in only:
        continue
    name = inp.name.replace(".input.json", "")
    data = json.loads(inp.read_text(encoding="utf-8"))
    out = out_dir / f"{name}.json"
    cmd = ["docker", "run", "--rm", "--user", "10000", "--read-only", "--network", "none",
           "--cpus", "2", "--memory", "1g", "--tmpfs", "/tmp",
           "-v", f"{TESTS}:/in:ro", "-v", f"{out_dir}:/out",
           "pzpn-scheduler", "--input", f"/in/{folder}/{inp.name}", "--output", f"/out/{name}.json"]
    t = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    secs = time.time() - t
    lim = limit_for(name, data)
    total += 1
    if proc.returncode == 137:
        verdict, scores = "ZABITY (pamięć?)", {}
    elif not out.exists():
        verdict, scores = f"BRAK WYNIKU (kod {proc.returncode})", {}
    else:
        exp_path = inp.with_name(f"{name}.expected.json")
        exp = json.loads(exp_path.read_text(encoding="utf-8")) if exp_path.exists() else None
        rep = validate(data, json.loads(out.read_text(encoding="utf-8")), exp)
        verdict = rep.get("verdict")
        scores = {k: v.get("score") for k, v in rep["conditions"].items()}
    late = secs > lim
    low = {k: v for k, v in scores.items() if isinstance(v, (int, float)) and v < 1.0}
    ok = verdict == "PASS" and not late and not low
    bad += not ok
    print(f"{'OK ' if ok else '!! '}{name:9} {verdict:6} {secs:5.1f}s / limit {lim}s  {low or ''}"
          f"{'  ZA DŁUGO' if late else ''}", flush=True)
    if not ok and proc.stderr:
        print("   ", proc.stderr.strip().splitlines()[-1])
print(f"\n{total} testów, {total - bad} bez uwag, {bad} do sprawdzenia")