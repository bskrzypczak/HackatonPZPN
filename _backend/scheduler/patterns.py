"""Minimum-break shortcut for even one-leg leagues: "patterns first, pairings free".

Every circle-method schedule (with its round shifts / reversal / home-away flip) has the minimum number
of breaks, n - 2, and that number depends only on its set of home/away patterns. We keep such a
pattern set, let CP-SAT assign the teams to the patterns (y[t, p]) and choose all pairings freely,
with every hard rule of the normal model. A solution has n - 2 breaks, which is the proven minimum
for one leg, so we can stop. A pattern set that does not fit is usually refuted in a fraction of a
second (e.g. when TV picks force some team to have two breaks), so the cost of trying is small.

Failure proves nothing about the instance: the main model stays the only source of INFEASIBLE_PROVEN."""
from __future__ import annotations

import time

from ortools.sat.python import cp_model

from .canonical import Variant
from .instance import Inst
from .model import Model


def pattern_sets(n: int, max_streak: int, legs: int = 1) -> list:
    """Distinct minimum-break pattern sets (lists of n rows of booleans: home in leg-1 round r).
    One leg: n - 2 breaks. Two mirrored legs: 3n - 6 breaks (the second leg repeats the first with venues
    swapped, so the leg-1 rows fix every break, including the ones at the seam between the legs)."""
    variants = []
    for flip in (False, True):
        for shift in range(n - 1):
            for rev in (False, True):
                v = Variant(n, legs, shift, rev, flip)
                if v.max_streak() <= max_streak:
                    variants.append(v)
    if not variants:
        return []
    best = min(v.breaks for v in variants)
    out, seen = [], set()
    for v in variants:
        if v.breaks != best:
            continue
        pats = [tuple(v.venue[p][r] == "H" for r in range(n - 1)) for p in range(n)]
        key = tuple(sorted(pats))
        if key not in seen:
            seen.add(key)
            out.append(pats)
    return out


def applicable(inst: Inst) -> bool:
    return inst.n >= 10 and not inst.odd and inst.legs == 1 and not inst.previous and not inst.mode


def applicable_mirrored(inst: Inst) -> bool:
    """Two mirrored legs (PRO): the same shortcut with 3n - 6 breaks."""
    return inst.n >= 10 and not inst.odd and inst.legs == 2 and not inst.previous and not inst.mode


def _fit(inst: Inst, sets: list, deadline: float, per_set: float, log=None, pro_data=None):
    n, L = inst.n, inst.L
    for k, pats in enumerate(sets):
        left = deadline - time.time()
        if left < 0.5:
            break
        mod = Model(inst, use_assumptions=False, soft=False, pro_data=pro_data)
        if pro_data is not None:
            from .pro_objectives import add_calm_round_constraints

            add_calm_round_constraints(mod, mod.pro_prepared)
        m = mod.m
        y = {(t, p): m.NewBoolVar(f"y{t}_{p}") for t in range(n) for p in range(n)}
        for t in range(n):
            m.AddExactlyOne(y[t, p] for p in range(n))
        for p in range(n):
            m.AddExactlyOne(y[t, p] for t in range(n))
        for t in range(n):
            for r in range(L):
                m.Add(mod.H[t, r] == sum(y[t, p] for p in range(n) if pats[p][r]))
        # breaks are fixed by the pattern set: drop the objective (method name differs between versions)
        clear = getattr(m, "clear_objective", None) or getattr(m, "ClearObjective", None)
        if clear:
            clear()
        else:
            m.Proto().ClearField("objective")
        s = cp_model.CpSolver()
        s.parameters.max_time_in_seconds = min(per_set, left)
        s.parameters.num_workers = 2
        st = s.Solve(m)
        if log:
            log(f"pattern set {k}: {s.StatusName(st)} in {s.WallTime():.2f}s")
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {key for key, v in mod.x.items() if s.Value(v)}
    return None


def fit_patterns(inst: Inst, deadline: float, per_set: float = 6.0, log=None):
    """Returns a set of (i, j, r) with i at home (leg 1) and n - 2 breaks, or None."""
    if not applicable(inst):
        return None
    return _fit(inst, pattern_sets(inst.n, inst.max_streak), deadline, per_set, log)


def fit_mirrored_patterns(inst: Inst, deadline: float, per_set: float = 4.0, log=None, pro_data=None):
    """Two mirrored legs: a leg-1 set of (i, j, r) whose full season has 3n - 6 breaks, or None."""
    if not applicable_mirrored(inst):
        return None
    return _fit(inst, pattern_sets(inst.n, inst.max_streak, legs=2), deadline, per_set, log, pro_data)


def twin_model(inst: Inst, max_breaks_per_team: int = 2) -> Model:
    """Normal model (all hard rules, objective: fewest breaks) restricted like the circle template:
    the teams form pairs ("twins") with opposite venues in every round, and no team has more than
    `max_breaks_per_team` breaks. This is a heuristic restriction - it can only miss solutions, never
    produce a wrong one - and it makes near-minimum schedules (e.g. n breaks when TV picks force a
    second break on some team) easy to find. Never used to claim infeasibility."""
    mod = Model(inst, use_assumptions=False, soft=False)
    m, n, L = mod.m, inst.n, inst.L
    twin = {}
    for t in range(n):
        for u in range(t + 1, n):
            twin[t, u] = twin[u, t] = m.NewBoolVar(f"tw{t}_{u}")
            for r in range(L):
                m.Add(mod.H[t, r] != mod.H[u, r]).OnlyEnforceIf(twin[t, u])
    for t in range(n):
        m.AddExactlyOne(twin[t, u] for u in range(n) if u != t)
        m.Add(sum(v for (i, _), v in mod.brk.items() if i == t) <= max_breaks_per_team)
    return mod