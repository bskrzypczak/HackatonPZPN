"""Command line: python solve.py --input data.json --output result.json [--basic|--pro] [--time-limit S] [--verbose]."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date

from ortools.sat.python import cp_model

from . import clock
from .explain import explain
from .instance import Inst, parse
from .lns import lns_changes
from .model import Model
from .patterns import applicable as patterns_applicable, fit_mirrored_patterns, fit_patterns, twin_model
from .pro_objectives import add_calm_round_constraints
from .search import Saver, solver_params, write_json_atomic, write_schedule
from .calendar import apply_calendar_to_result
from .calendar import build_calendar_plan
from .referees import RefereeAssignmentError, RefereeAssignmentTimeout, assign_referees
from .reports import build_reports
from .timeslots import DEFAULT_TIMESLOTS, TimeslotAssignmentError, assign_match_slots


PRO_BUDGET = 45.0


def default_budget(inst: Inst) -> float:
    """Seconds for the whole process. Card limits: 10 s for 8 teams, 20 s for K3/K4/K23, 60 s for the
    other 16-team tests; budgets leave room for start-up and (in the API) transmission."""
    if inst.n <= 8:
        return 7.0
    if set(inst.scored) & {"K3", "K4", "K23"} or inst.mode == "in_season" or inst.odd or inst.n > 16:
        return 17.0
    return 50.0


def _prepare_pro_instance(raw: dict, teams_data: dict | None, calendar_data: dict | None) -> tuple[dict, list[str]]:
    raw = dict(raw)
    if not teams_data:
        return raw, []

    warnings = []
    team_names = set(raw.get("teams", []))
    security_pairs = list(raw.get("security_pairs", []))
    for index, pair in enumerate(teams_data.get("shared_stadiums", []), start=1):
        if set(pair) <= team_names:
            security_pairs.append({"id": f"PRO_SHARED_{index}", "teams": pair})
    raw["security_pairs"] = security_pairs

    round_dates = []
    plan = None
    if calendar_data:
        try:
            rounds = len(raw["teams"]) if len(raw["teams"]) % 2 else len(raw["teams"]) - 1
            plan = build_calendar_plan(calendar_data, 2 * rounds)
            round_dates = [
                (item["round"], date.fromisoformat(item["date"]))
                for item in plan["round_dates"]
            ]
        except (KeyError, ValueError):
            plan = None

    home_forbidden = list(raw.get("home_forbidden", []))
    home_wishes = list(raw.get("pro_home_wishes", []))
    if round_dates:
        for index, wish in enumerate(teams_data.get("wishes", []), start=1):
            if wish.get("team") not in team_names:
                continue
            start = date.fromisoformat(wish["from"])
            end = date.fromisoformat(wish["to"])
            matching_rounds = [number for number, day in round_dates if start <= day <= end]
            if wish["type"] == "away_only" and matching_rounds:
                home_forbidden.append({
                    "id": f"PRO_WISH_{index}",
                    "team": wish["team"],
                    "rounds": matching_rounds,
                })
            elif wish["type"] in ("home", "home_on") and matching_rounds:
                home_wishes.extend({"team": wish["team"], "round": number} for number in matching_rounds)
            elif wish["type"] in ("away_only", "home", "home_on"):
                warnings.append(f"Życzenie PRO_WISH_{index} nie obejmuje dat żadnej kolejki.")
        for event in plan["local_event_wishes"]:
            if event.get("team") not in team_names:
                continue
            if event.get("wish") == "home":
                home_wishes.append({"team": event["team"], "round": event["round"]})
    elif teams_data.get("wishes"):
        warnings.append("Nie zastosowano życzeń klubów z datami: do ich mapowania wymagany jest poprawny --calendar.")

    raw["home_forbidden"] = home_forbidden
    raw["pro_home_wishes"] = home_wishes
    raw["pro_showcase_rounds"] = [
        event["round"] for event in (plan or {}).get("local_event_wishes", [])
        if event.get("wish") == "showcase"
    ]
    return raw, warnings


def _run_schedule(
    raw: dict,
    out_path: str,
    budget: float | None = None,
    log: bool = False,
    mode: str = "basic",
    teams_data: dict | None = None,
    calendar_data: dict | None = None,
) -> None:
    """Solves one instance and writes the result file (also on timeout: best solution so far)."""
    if mode not in ("basic", "pro"):
        write_json_atomic(out_path, {"status": "INVALID_INPUT", "reason": "Tryb musi być BASIC albo PRO"})
        return
    if mode == "pro":
        raw = dict(raw)
        raw["legs"] = 2
        raw, pro_warnings = _prepare_pro_instance(raw, teams_data, calendar_data)
    else:
        pro_warnings = []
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
        pro_enabled = mode == "pro" and teams_data is not None
        if pro_enabled:
            mod = Model(inst, use_assumptions=False, soft=soft, objective="breaks", pro_data=teams_data)
            add_calm_round_constraints(mod, mod.pro_prepared)
            # skrót: wzory dom/wyjazd z metody kołowej dają w sezonie lustrzanym minimum 3n - 6 przerw
            mirrored = fit_mirrored_patterns(inst, time.time() + remaining * 0.15,
                                             log=(lambda s: print(s, file=sys.stderr)) if log else None,
                                             pro_data=teams_data)
            if mirrored:
                for key, var in mod.x.items():
                    mod.m.AddHint(var, 1 if key in mirrored else 0)
            phase_one = solver_params(remaining * 0.4, hint=bool(inst.previous) or bool(mirrored))
            saver = Saver(mod, out_path, log)
            status = phase_one.Solve(mod.m, saver)
            if log:
                print(f"[{clock.elapsed():5.1f}s] PRO breaks soft={soft} status={phase_one.StatusName(status)} solutions={saver.count}",
                      file=sys.stderr)
            if saver.count:
                best_breaks = sum(phase_one.Value(value) for value in mod.brk.values())
                config = mod.pro_prepared["config"]
                break_limit = best_breaks + int(config["break_slack"])
                remaining = deadline - time.time()
                if remaining > 0.3:
                    pro_mod = Model(
                        inst,
                        use_assumptions=False,
                        soft=soft,
                        objective="pro",
                        pro_data=teams_data,
                        break_limit=break_limit,
                    )
                    # start from the phase-one schedule, so the objectives phase is never left empty-handed
                    for key, var in pro_mod.x.items():
                        pro_mod.m.AddHint(var, 1 if key in saver.best_x else 0)
                    pro_saver = Saver(pro_mod, out_path, log)
                    pro_solver = solver_params(remaining, hint=True)
                    pro_status = pro_solver.Solve(pro_mod.m, pro_saver)
                    if log:
                        print(f"[{clock.elapsed():5.1f}s] PRO objectives soft={soft} "
                              f"status={pro_solver.StatusName(pro_status)} solutions={pro_saver.count}",
                              file=sys.stderr)
                if pro_warnings:
                    with open(out_path, encoding="utf-8") as result_file:
                        result = json.load(result_file)
                    result["warnings"] = pro_warnings
                    write_json_atomic(out_path, result)
                return
            if status == cp_model.INFEASIBLE and not soft:
                write_json_atomic(out_path, {"status": "INFEASIBLE_PROVEN", "conflict": explain(inst, deadline) or []})
                return
            continue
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


def run(
    raw: dict,
    out_path: str,
    budget: float | None = None,
    log: bool = False,
    mode: str = "basic",
    teams_data: dict | None = None,
    calendar_data: dict | None = None,
    timeslots_data: dict | None = None,
    referees_data: dict | None = None,
) -> None:
    """Solve the schedule, then assign PRO fixtures to timeslots and referees."""
    if mode != "pro":
        _run_schedule(raw, out_path, budget, log, mode, teams_data, calendar_data)
        return

    # PRO nie jest oceniany limitami jury: dostaje więcej czasu na terminarz, godziny i sędziów
    pro_inst = parse({**raw, "legs": 2})
    total_budget = budget or (max(PRO_BUDGET, default_budget(pro_inst)) if pro_inst.n >= 16 else default_budget(pro_inst))
    # time left for the timeslot and referee stages (each needs a few seconds for a full season)
    slot_reserve = max(1.0, total_budget * (0.4 if referees_data is not None else 0.25))
    _run_schedule(
        raw,
        out_path,
        max(0.5, total_budget - slot_reserve),
        log,
        mode,
        teams_data,
        calendar_data,
    )
    if not os.path.exists(out_path):
        return

    with open(out_path, encoding="utf-8") as result_file:
        result = json.load(result_file)
    if calendar_data:
        result = apply_calendar_to_result(result, calendar_data)
    if result.get("status") == "FEASIBLE":
        remaining = max(0.2, total_budget - (time.time() - clock.T0))
        if referees_data is not None:
            remaining = max(0.5, remaining / 2)  # the other half is for the referees
        try:
            result = assign_match_slots(
                result,
                teams_data,
                calendar_data,
                timeslots_data if timeslots_data is not None else DEFAULT_TIMESLOTS,
                time_limit=remaining,
            )
            if referees_data is not None:
                remaining = max(1.0, total_budget - (time.time() - clock.T0))
                result = assign_referees(
                    result,
                    teams_data,
                    referees_data,
                    time_limit=remaining,
                )
        except RefereeAssignmentTimeout as error:
            # brak czasu na sędziów nie kasuje gotowego terminarza
            result.setdefault("warnings", []).append(f"Mecze bez obsady sędziowskiej: {error}")
        except TimeslotAssignmentError as error:
            if "limicie czasu" in str(error):
                result.setdefault("warnings", []).append(f"Mecze bez przydzielonych godzin: {error}")
            else:
                result = {"status": "INVALID_INPUT", "reason": str(error)}
        except RefereeAssignmentError as error:
            result = {"status": "INVALID_INPUT", "reason": str(error)}
    if result.get("status") == "FEASIBLE":
        result["reports"] = build_reports(
            result,
            teams_data,
            timeslots_data if timeslots_data is not None else DEFAULT_TIMESLOTS,
        )
    write_json_atomic(out_path, result)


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
    loaded_data = {}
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
        loaded_data[kind] = value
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
    run(
        raw,
        a.output,
        a.time_limit,
        a.verbose,
        mode="pro" if a.pro else "basic",
        teams_data=loaded_data.get("teams") if a.pro else None,
        calendar_data=loaded_data.get("calendar") if a.pro else None,
        timeslots_data=loaded_data.get("timeslots") if a.pro else None,
        referees_data=loaded_data.get("referees") if a.pro else None,
    )
    return 0