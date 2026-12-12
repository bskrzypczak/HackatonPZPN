"""Command line: python solve.py --input data.json --output result.json [--time-limit S] [--verbose]."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from ortools.sat.python import cp_model

from . import clock
from .canonical import find_canonical
from .explain import explain
from .instance import Inst, parse
from .lns import lns_changes
from .model import Model
from .search import Saver, solver_params, write_json_atomic, write_schedule


def default_budget(inst: Inst) -> float:
    """Seconds for the whole process. Card limits: 10 s for 8 teams, 20 s for K3/K4/K23, 60 s for the
    other 16-team tests; budgets leave room for start-up and (in the API) transmission."""
    if inst.n <= 8:
        return 7.0
    if set(inst.scored) & {"K3", "K4", "K23"} or inst.mode == "in_season" or inst.odd or inst.n > 16:
        return 17.0
    return 50.0


def run(raw: dict, out_path: str, budget: float | None = None, log: bool = False) -> None:
    """Solves one instance and writes the result file (also on timeout: best solution so far)."""
    inst = parse(raw)
    if inst.odd and not inst.allow_byes:
        write_json_atomic(out_path, {"status": "INVALID_INPUT", "reason": "H1: odd number of teams without allow_byes"})
        return
    deadline = clock.T0 + (budget or default_budget(inst))
    has_soft = bool(set(inst.scored) & {"K6", "K7", "K8"})
    # first try with the scored soft conditions as hard ones; if impossible, fall back to the hard rules only
    attempts = [True, False] if has_soft else [False]
    for soft in attempts:
        remaining = deadline - time.time()
        if remaining < 0.3:
            break
        share = remaining * (0.55 if (soft and len(attempts) > 1) else 1.0)
        mod = Model(inst, use_assumptions=False, soft=soft)
        if mod.obj_kind == "breaks" and inst.n >= 16 and not inst.odd and "K3" not in inst.scored and not soft \
                and len(inst.tv) <= inst.n // 2:
            # constructive shortcut: a relabelled circle schedule with the minimum number of breaks
            found = find_canonical(inst, min(deadline - 1.0, time.time() + 2.5), (lambda s: print(s, file=sys.stderr)) if log else None)
            if found and inst.legs == 1 and found[1] == inst.n - 2:
                write_schedule(out_path, mod, found[0])  # n - 2 is the proven minimum for one leg
                return
        share = (deadline - time.time()) * (0.55 if (soft and len(attempts) > 1) else 1.0)
        if mod.obj_kind == "changes":
            share = min(share, 3.0)  # then large-neighbourhood search
        saver = Saver(mod, out_path, log)
        s = solver_params(share, hint=bool(inst.previous))
        st = s.Solve(mod.m, saver)
        if log:
            print(f"[{clock.elapsed():5.1f}s] soft={soft} status={s.StatusName(st)} solutions={saver.count}", file=sys.stderr)
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE) and saver.count:
            if mod.obj_kind == "changes" and st == cp_model.FEASIBLE and time.time() < deadline - 1.5:
                lns_changes(mod, saver, out_path, deadline, log)
            return
        if st == cp_model.INFEASIBLE and not soft:
            # INFEASIBLE_PROVEN only after the solver has proven it; otherwise UNKNOWN below
            write_json_atomic(out_path, {"status": "INFEASIBLE_PROVEN", "conflict": explain(inst, deadline) or []})
            return
    if not os.path.exists(out_path):
        write_json_atomic(out_path, {"status": "UNKNOWN"})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="PZPN 2026 league scheduler")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--time-limit", type=float, help="seconds for the whole process (default depends on the data)")
    ap.add_argument("--verbose", action="store_true", help="progress to stderr")
    a = ap.parse_args(argv)
    with open(a.input, encoding="utf-8") as f:
        raw = json.load(f)
    if os.path.exists(a.output):
        os.remove(a.output)
    run(raw, a.output, a.time_limit, a.verbose)
    return 0
