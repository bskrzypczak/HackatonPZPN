"""Conflict reports (K19/K20): a core of contradictory conditions, reduced to an irreducible set."""
from __future__ import annotations

import time

from ortools.sat.python import cp_model

from .model import Model
from .search import solver_params


def explain(inst, deadline):
    """Returns ids of conditions that cannot hold together (irreducible when time allows), or
    None if the model with assumptions is not proven infeasible."""
    mod = Model(inst, use_assumptions=True, soft=False, objective=None)
    ids = list(mod.lit)
    if not ids:
        return []

    def solve_with(keep, limit):
        mod.m.ClearAssumptions()
        mod.m.AddAssumptions([mod.lit[c] for c in keep])
        s = solver_params(limit)
        return s.Solve(mod.m), s

    st, s = solve_with(ids, max(1.0, deadline - time.time()))
    if st != cp_model.INFEASIBLE:
        return None
    core_idx = set(s.SufficientAssumptionsForInfeasibility())
    keep = [c for c in ids if mod.lit[c].Index() in core_idx] or ids
    # deletion filter: drop a condition if the rest is still contradictory
    for c in list(keep):
        if time.time() > deadline - 0.3:
            break
        trial = [k for k in keep if k != c]
        st2, s2 = solve_with(trial, min(2.0, max(0.3, deadline - time.time() - 0.2)))
        if st2 == cp_model.INFEASIBLE:
            suf = set(s2.SufficientAssumptionsForInfeasibility())
            keep = [k for k in trial if mod.lit[k].Index() in suf] or trial
    return keep
