"""Solver setup and anytime output: every improved solution is written to disk atomically."""
from __future__ import annotations

import json
import os
import sys

from ortools.sat.python import cp_model

from . import clock
from .model import Model


def write_json_atomic(path, obj):
    d = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(d, f".{os.path.basename(path)}.tmp{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def write_schedule(path, mo: Model, xs):
    write_json_atomic(path, {"status": "FEASIBLE", "matches": mo.matches_from(xs)})


def solver_params(limit, workers=2, seed=0, hint=False):
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = max(0.2, limit)
    s.parameters.num_workers = workers
    s.parameters.random_seed = seed
    if hint:
        s.parameters.repair_hint = True
        s.parameters.hint_conflict_limit = 50000
    return s


class Saver(cp_model.CpSolverSolutionCallback):
    """Writes every improved solution immediately (the file on disk counts at the deadline)."""

    def __init__(self, model: Model, path, log=False):
        super().__init__()
        self.model, self.path, self.log = model, path, log
        self.count = 0
        self.best_x: set = set()

    def on_solution_callback(self):
        self.count += 1
        self.best_x = {k for k, v in self.model.x.items() if self.BooleanValue(v)}
        write_schedule(self.path, self.model, self.best_x)
        if self.log:
            obj = self.ObjectiveValue() if self.model.obj_kind else "-"
            print(f"[{clock.elapsed():5.1f}s] solution {self.count} obj={obj}", file=sys.stderr)


class SubSaver(cp_model.CpSolverSolutionCallback):
    """Keeps the last solution of a cloned sub-model (its variable indices equal the original's)."""

    def __init__(self, model: Model):
        super().__init__()
        self.model, self.xs = model, None

    def on_solution_callback(self):
        self.xs = {k for k, v in self.model.x.items() if self.BooleanValue(v)}
