"""Regression run against the API: every pool test from scratch, one summary table at the end.

The API keeps the BEST result per test, so the points on the website never drop - a regression is only
visible in the result of each run. This script runs everything and reports each run on its own.

Put it next to run.py / client.py / solve.py / .env and run:
    python run_all.py              (all kinds, ~15 min)
    python run_all.py K5 L5 base   (only those kinds)
The full log is saved to run_all_<time>.log.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = sys.argv[1:] or ["base", "K1", "K3", "K4", "K5", "K6", "K7", "K8", "K13", "K14", "K15", "K16",
                         "K17", "K18", "K19", "K20", "K23", "L1", "L2", "L4", "L5"]
# card limits for the whole process (seconds)
LIMIT = {"K3": 20, "K4": 20, "K23": 20}

log_path = HERE / time.strftime("run_all_%Y%m%d_%H%M%S.log")
rows = []
with open(log_path, "w", encoding="utf-8") as log:
    for kind in KINDS:
        count = 5 if kind == "base" else 4
        for p in range(1, count + 1):
            name = f"{kind}_p{p:02d}"
            out = subprocess.run([sys.executable, "run.py", "--kind", kind, "--test", name], cwd=HERE,
                                 capture_output=True, text=True).stdout
            log.write(f"===== {name}\n{out}\n")
            log.flush()
            secs = re.search(r"finished in ([\d.]+) s", out)
            secs = float(secs.group(1)) if secs else None
            verdict = "PASS" if "PASS" in out else ("FAIL" if "FAIL" in out else "BŁĄD")
            scores = dict(re.findall(r"^\s+([KL]\d+): ([\d.]+)", out, flags=re.M))
            low = {k: v for k, v in scores.items() if float(v) < 1.0}
            limit = 10 if kind == "base" else LIMIT.get(kind, 60)
            slow = secs is not None and secs > limit * 0.9
            rows.append((name, verdict, secs, low, slow))
            mark = "OK " if verdict == "PASS" and not low and not slow else "!! "
            print(f"{mark}{name:10} {verdict:5} {secs if secs is not None else '?':>6} s  {low or ''}"
                  f"{'  (blisko limitu czasu!)' if slow else ''}", flush=True)
            time.sleep(3)  # API limit: 1 request per second

bad = [r for r in rows if r[1] != "PASS" or r[3] or r[4]]
print(f"\n{len(rows)} testów, {len(rows) - len(bad)} bez uwag, {len(bad)} do sprawdzenia. Log: {log_path.name}")
for name, verdict, secs, low, slow in bad:
    print(f"  {name}: {verdict}, {secs} s, poniżej 1.0: {low or '-'}{', blisko limitu czasu' if slow else ''}")