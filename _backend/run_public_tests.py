"""Runs the solver on every public test and checks it with the jury validator.

    python run_public_tests.py [name-fragment] [--limit SECONDS]
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TESTS = ROOT / "public_tests"
pat = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ""
lim = sys.argv[sys.argv.index("--limit") + 1] if "--limit" in sys.argv else None

for t in json.load(open(TESTS / "index.json", encoding="utf-8")):
    if pat and pat not in t["test"]:
        continue
    out = tempfile.mktemp(suffix=".json")
    cmd = [sys.executable, str(ROOT / "solve.py"), "--input", str(TESTS / t["input"]), "--output", out]
    if lim:
        cmd += ["--time-limit", lim]
    t0 = time.time()
    try:
        subprocess.run(cmd, timeout=float(lim or 60) + 5, capture_output=True)
    except subprocess.TimeoutExpired:
        pass
    dt = time.time() - t0
    r = subprocess.run([sys.executable, "-m", "validator", "--input", str(TESTS / t["input"]), "--output", out,
                        "--expected", str(TESTS / t["expected"]), "--json"], capture_output=True, text=True, cwd=ROOT)
    rep = json.loads(r.stdout)
    cond = {k: v["score"] for k, v in rep["conditions"].items()}
    print(f"{t['test']:8} {rep['verdict']:5} {dt:5.1f}s breaks={rep['breaks']} changes={rep['changed_matches']} {cond}")
    for e in rep["errors"][:4]:
        print("     ", e)
