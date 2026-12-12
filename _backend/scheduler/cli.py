"""Command line: python solve.py --input data.json --output result.json [--basic|--pro] [--time-limit S] [--verbose]."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from ortools.sat.python import cp_model

from . import clock
from .explain import explain
from .instance import Inst, parse
from .lns import lns_changes
from .model import Model
from .patterns import applicable as patterns_applicable, fit_patterns, twin_model
from .search import Saver, solver_params, write_json_atomic, write_schedule
from .calendar import apply_calendar_to_result


def default_budget(inst: Inst) -> float:
    """Seconds for the whole process. Card limits: 10 s for 8 teams, 20 s for K3/K4/K23, 60 s for the
    other 16-team tests; budgets leave room for start-up and (in the API) transmission."""
    if inst.n <= 8:
        return 7.0
    if set(inst.scored) & {"K3", "K4", "K23"} or inst.mode == "in_season" or inst.odd or inst.n > 16:
        return 17.0
    return 50.0


def run(raw: dict, out_path: str, budget: float | None = None, log: bool = False, mode: str = "basic") -> None:
    """Solves one instance and writes the result file (also on timeout: best solution so far)."""
    if mode not in ("basic", "pro"):
        write_json_atomic(out_path, {"status": "INVALID_INPUT", "reason": "Tryb musi być BASIC albo PRO"})
        return
    if mode == "pro":
        raw = dict(raw)
        raw["legs"] = 2
    inst = parse(raw)
    if inst.odd and not inst.allow_byes:
        write_json_atomic(out_path, {"status": "INVALID_INPUT", "reason": "H1: odd number of teams without allow_byes"})
        return
    deadline = clock.T0 + (budget or default_budget(inst))
    has_soft = bool(set(inst.scored) & {"K6", "K7", "K8"})
    # first try with the scored soft conditions as hard ones; if impossible, fall back to the hard rules only
    attempts = [True, False] if has_soft else [False]
    bounded = False
    for soft in attempts:
        remaining = deadline - time.time()
        if remaining < 0.3:
            break
        share = remaining * (0.55 if (soft and len(attempts) > 1) else 1.0)
        mod = Model(inst, use_assumptions=False, soft=soft)
        if mod.obj_kind == "breaks" and not soft and patterns_applicable(inst):
            # shortcut: minimum-break home/away patterns with free pairings (n - 2 breaks = proven minimum)
            found = fit_patterns(inst, min(deadline - 2.0, time.time() + 25.0),
                                 log=(lambda s: print(s, file=sys.stderr)) if log else None)
            if found:
                write_schedule(out_path, mod, found)
                return
            # second shortcut: template-like "twin" schedules (each team <= 2 breaks), written as they improve
            tw = twin_model(inst)
            tsaver = Saver(tw, out_path, log)
            ts = solver_params(min(20.0, deadline - time.time() - 3.0))
            tst = ts.Solve(tw.m, tsaver)
            if log:
                print(f"[{clock.elapsed():5.1f}s] twins status={ts.StatusName(tst)} solutions={tsaver.count}", file=sys.stderr)
            if tsaver.count:
                best = sum(1 for (i, rr), b in tw.brk.items() if ts.Value(b))
                if best <= inst.n - 2:
                    return  # proven minimum for one leg
                mod.add(sum(mod.brk.values()) <= best - 1)  # the main model may only improve on it
                bounded = True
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
        if bounded and os.path.exists(out_path):
            return  # the main model could not beat the twin schedule already on disk
        if st == cp_model.INFEASIBLE and not soft:
            # INFEASIBLE_PROVEN only after the solver has proven it; otherwise UNKNOWN below
            write_json_atomic(out_path, {"status": "INFEASIBLE_PROVEN", "conflict": explain(inst, deadline) or []})
            return
    if not os.path.exists(out_path):
        write_json_atomic(out_path, {"status": "UNKNOWN"})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="PZPN 2026 league scheduler")
    ap.add_argument("--input")
    ap.add_argument("--output")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--basic", action="store_true", help="tryb konkursowy BASIC (domyslny)")
    mode.add_argument("--pro", action="store_true", help="tryb PRO: pelny sezon, dwie rundy z lustrem")
    ap.add_argument("--time-limit", type=float, help="seconds for the whole process (default depends on the data)")
    ap.add_argument("--verbose", action="store_true", help="progress to stderr")
    ap.add_argument("--teams", help="plik JSON z danymi drużyn PRO")
    ap.add_argument("--referees", help="plik JSON z danymi sędziów PRO")
    ap.add_argument("--calendar", help="plik JSON z kalendarzem PRO")
    ap.add_argument("--timeslots", help="plik JSON ze slotami PRO")
    ap.add_argument("--validate-data", action="store_true", help="sprawdź podane pliki PRO i zakończ bez układania terminarza")
    a = ap.parse_args(argv)

    from .pro_data import validate_pro_data

    data_paths = {
        "teams": a.teams,
        "referees": a.referees,
        "calendar": a.calendar,
        "timeslots": a.timeslots,
    }
    selected = [(kind, path) for kind, path in data_paths.items() if path]
    if a.validate_data and (a.input or a.output):
        ap.error("--validate-data nie łączy się z --input ani --output")
    if a.validate_data and not selected:
        ap.error("--validate-data wymaga co najmniej jednego pliku: --teams, --referees, --calendar lub --timeslots")
    if bool(a.input) != bool(a.output):
        ap.error("--input i --output muszą być podane razem")
    if not a.validate_data and not a.input:
        ap.error("podaj --input i --output do układania terminarza albo --validate-data z plikami PRO")

    validation_errors = []
    for kind, path in selected:
        try:
            with open(path, encoding="utf-8") as f:
                value = json.load(f)
        except OSError as e:
            validation_errors.append(f"--{kind} ({path}): nie można odczytać pliku: {e.strerror or e}")
            continue
        except UnicodeDecodeError:
            validation_errors.append(f"--{kind} ({path}): plik nie jest poprawnym tekstem UTF-8.")
            continue
        except json.JSONDecodeError as e:
            validation_errors.append(f"--{kind} ({path}): niepoprawny JSON w wierszu {e.lineno}, kolumnie {e.colno}.")
            continue
        validation_errors.extend(f"--{kind} ({path}): {message}" for message in validate_pro_data(kind, value))
    if validation_errors:
        for message in validation_errors:
            print(message, file=sys.stderr)
        return 2
    if a.validate_data:
        print("Poprawne pliki PRO: " + ", ".join(f"--{kind}" for kind, _ in selected))
        return 0

    with open(a.input, encoding="utf-8") as f:
        raw = json.load(f)
    if os.path.exists(a.output):
        os.remove(a.output)
    run(raw, a.output, a.time_limit, a.verbose, mode="pro" if a.pro else "basic")
    if a.pro:
        calendar_path = next((path for kind, path in selected if kind == "calendar"), None)
        if calendar_path:
            with open(calendar_path, encoding="utf-8") as f:
                calendar = json.load(f)
            with open(a.output, encoding="utf-8") as f:
                result = json.load(f)
            write_json_atomic(a.output, apply_calendar_to_result(result, calendar))
    return 0