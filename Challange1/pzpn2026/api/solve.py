"""PZPN 2026 - Challenge 1: league scheduler (CP-SAT).

Usage: python solve.py --input data.json --output result.json [--time-limit SECONDS]

Model: leg 1 only (leg 2 is the mirror), odd leagues get no dummy team: byes are explicit
variables (a team that pauses has neither H nor A in that round, which interrupts a streak
and is not a break).
"""
from __future__ import annotations

import time

T0 = time.time()  # start of the clock BEFORE the heavy imports: the limit counts the whole process

import argparse
import json
import os
import sys
from dataclasses import dataclass, field

from ortools.sat.python import cp_model


# ----------------------------------------------------------------------------- input
@dataclass
class Inst:
    raw: dict
    teams: list
    legs: int = 1
    allow_byes: bool = False
    max_streak: int = 3
    max_breaks_per_team: int | None = None
    scored: list = field(default_factory=list)
    mode: str | None = None
    played: int = 0
    previous: list = field(default_factory=list)  # (round0, home, away)
    tv: list = field(default_factory=list)
    sec_pairs: list = field(default_factory=list)
    h_forb: list = field(default_factory=list)
    h_req: list = field(default_factory=list)
    f_match: list = field(default_factory=list)
    sep: list = field(default_factory=list)
    groups: list = field(default_factory=list)

    @property
    def n(self):
        return len(self.teams)

    @property
    def odd(self):
        return self.n % 2 == 1

    @property
    def L(self):  # rounds per leg
        return self.n if self.odd else self.n - 1

    @property
    def R(self):
        return self.legs * self.L


def parse(d: dict) -> Inst:
    teams = list(d["teams"])
    inst = Inst(raw=d, teams=teams, legs=d.get("legs", 1), allow_byes=bool(d.get("allow_byes", False)))
    inst.max_streak = d.get("max_streak", 3)
    inst.max_breaks_per_team = d.get("max_breaks_per_team")
    inst.scored = list(d.get("scored", []))
    inst.mode = d.get("mode")
    inst.tv = list(d.get("tv_picks", [])) + list(d.get("new_tv_picks", []))
    inst.sec_pairs = list(d.get("security_pairs", []))
    inst.h_forb = list(d.get("home_forbidden", []))
    inst.h_req = list(d.get("home_required", []))
    inst.f_match = list(d.get("forbidden_match", []))
    inst.sep = list(d.get("separated_matches", []))
    inst.groups = list(d.get("security_groups", []))
    if inst.mode == "in_season":
        inst.played = int(d.get("played_rounds", 0))
        inst.previous = [(m["round"] - 1, m["home"], m["away"]) for m in d.get("previous_schedule", [])]
    return inst


# ----------------------------------------------------------------------------- model
class Model:
    """CP-SAT model of the schedule. Conditions with an id get an enforcement literal."""

    def __init__(self, inst: Inst, use_assumptions=False, soft=True, objective="auto"):
        self.inst = inst
        self.m = cp_model.CpModel()
        self.use_assumptions = use_assumptions
        self.lit: dict[str, cp_model.IntVar] = {}  # condition id -> enforcement literal
        self.idx = {t: i for i, t in enumerate(inst.teams)}
        self._ml = {}
        self.build(soft, objective)

    # -- helpers
    def enforce(self, cid):
        """Returns list to pass to OnlyEnforceIf (empty = always)."""
        if not self.use_assumptions or cid is None:
            return []
        if cid not in self.lit:
            self.lit[cid] = self.m.NewBoolVar(f"e_{cid}")
        return [self.lit[cid]]

    def add(self, expr, cid=None):
        c = self.m.Add(expr)
        e = self.enforce(cid)
        if e:
            c.OnlyEnforceIf(e)
        return c

    def add_clause(self, lits, cid=None):
        c = self.m.AddBoolOr(lits)
        e = self.enforce(cid)
        if e:
            c.OnlyEnforceIf(e)

    def meet(self, i, j, r):
        """Expression: i and j play in leg-round r (0..L-1)."""
        return self.x[i, j, r] + self.x[j, i, r]

    def full_home(self, i, rr):
        L = self.inst.L
        return self.H[i, rr] if rr < L else self.A[i, rr - L]

    def full_away(self, i, rr):
        L = self.inst.L
        return self.A[i, rr] if rr < L else self.H[i, rr - L]

    def meet_full(self, i, j, rr):
        return self.meet(i, j, rr % self.inst.L)

    # -- build
    def build(self, soft, objective):
        inst, m = self.inst, self.m
        n, L, R = inst.n, inst.L, inst.R
        T = range(n)
        x = {}
        for i in T:
            for j in T:
                if i != j:
                    for r in range(L):
                        x[i, j, r] = m.NewBoolVar(f"x{i}_{j}_{r}")
        self.x = x
        bye = {}
        if inst.odd:
            for i in T:
                for r in range(L):
                    bye[i, r] = m.NewBoolVar(f"b{i}_{r}")
        self.bye = bye
        H, A = {}, {}
        for i in T:
            for r in range(L):
                H[i, r] = m.NewBoolVar(f"H{i}_{r}")
                A[i, r] = m.NewBoolVar(f"A{i}_{r}")
                m.Add(H[i, r] == sum(x[i, j, r] for j in T if j != i))
                m.Add(A[i, r] == sum(x[j, i, r] for j in T if j != i))
                if inst.odd:
                    m.Add(H[i, r] + A[i, r] + bye[i, r] == 1)
                else:
                    m.Add(H[i, r] + A[i, r] == 1)
        self.H, self.A = H, A
        # every pair exactly once in a leg (H3)
        for i in T:
            for j in range(i + 1, n):
                m.Add(sum(x[i, j, r] + x[j, i, r] for r in range(L)) == 1)
        if inst.odd:
            for i in T:
                m.Add(sum(bye[i, r] for r in range(L)) == 1)
            for r in range(L):
                m.Add(sum(bye[i, r] for i in T) == 1)

        # in-season: played rounds are frozen
        if inst.previous:
            prev = {(r, self.idx[h], self.idx[a]) for r, h, a in inst.previous}
            for (r, i, j) in prev:
                if r < inst.played:
                    m.Add(x[i, j, r] == 1)
            for r in range(inst.played):
                for i in T:
                    for j in T:
                        if i != j and (r, i, j) not in prev:
                            m.Add(x[i, j, r] == 0)
            # hint: previous schedule
            for i in T:
                for j in T:
                    if i != j:
                        for r in range(L):
                            m.AddHint(x[i, j, r], 1 if (r, i, j) in prev else 0)
            for i in T:
                for r in range(L):
                    h = sum(1 for j in T if j != i and (r, i, j) in prev)
                    a = sum(1 for j in T if j != i and (r, j, i) in prev)
                    m.AddHint(H[i, r], h)
                    m.AddHint(A[i, r], a)
                    if inst.odd:
                        m.AddHint(bye[i, r], 1 - h - a)

        # TV picks (H4)
        for p in inst.tv:
            u, v = self.idx[p["teams"][0]], self.idx[p["teams"][1]]
            rr = p["round"] - 1
            home = p.get("home")
            if home is None:
                self.add(self.meet_full(u, v, rr) == 1, p["id"])
            else:
                h, a = (u, v) if home == p["teams"][0] else (v, u)
                if rr >= L:
                    h, a = a, h
                self.add(x[h, a, rr % L] == 1, p["id"])
        # security pairs (H5)
        for sp in inst.sec_pairs:
            a, b = (self.idx[t] for t in sp["teams"])
            for rr in range(R):
                self.add_clause([self.full_home(a, rr).Not(), self.full_home(b, rr).Not()], sp["id"])
        # groups (K17)
        for g in inst.groups:
            ts = [self.idx[t] for t in g["teams"]]
            for rr in range(R):
                self.add(sum(self.full_home(t, rr) for t in ts) <= g["max_home"], g["id"])
        # home forbidden / required (K13, K14)
        for z in inst.h_forb:
            t = self.idx[z["team"]]
            for r in z["rounds"]:
                self.add(self.full_home(t, r - 1) == 0, z["id"])
        for z in inst.h_req:
            t = self.idx[z["team"]]
            for r in z["rounds"]:
                self.add(self.full_home(t, r - 1) == 1, z["id"])
        # forbidden match (K15)
        for f in inst.f_match:
            a, b = (self.idx[t] for t in f["teams"])
            for r in f["rounds"]:
                self.add(self.meet_full(a, b, r - 1) == 0, f["id"])
        # separated matches (K16)
        for s in inst.sep:
            (a, b), (c, d) = ([self.idx[t] for t in pr] for pr in s["matches"])
            gap = s["min_gap"]
            for r1 in range(R):
                for r2 in range(R):
                    if abs(r1 - r2) < gap:
                        self._sep_clause(a, b, c, d, r1, r2, s["id"])
        # streaks (H6 / K18)
        S = inst.max_streak
        for i in T:
            for s0 in range(R - S):
                m.Add(sum(self.full_home(i, rr) for rr in range(s0, s0 + S + 1)) <= S)
                m.Add(sum(self.full_away(i, rr) for rr in range(s0, s0 + S + 1)) <= S)

        # breaks
        brk = {}
        for i in T:
            for rr in range(1, R):
                b = m.NewBoolVar(f"k{i}_{rr}")
                m.Add(b >= self.full_home(i, rr - 1) + self.full_home(i, rr) - 1)
                m.Add(b >= self.full_away(i, rr - 1) + self.full_away(i, rr) - 1)
                brk[i, rr] = b
        self.brk = brk
        total_breaks = sum(brk.values())

        sc = set(inst.scored)
        if soft:
            if "K6" in sc:
                for i in T:
                    m.Add(brk[i, 1] == 0)
                    m.Add(brk[i, R - 1] == 0)
            if "K7" in sc and inst.max_breaks_per_team is not None:
                for i in T:
                    m.Add(sum(brk[i, rr] for rr in range(1, R)) <= inst.max_breaks_per_team)
            if "K8" in sc:
                half = L // 2
                for leg in range(inst.legs):
                    for rng in (range(leg * L, leg * L + half), range(leg * L + half, (leg + 1) * L)):
                        for i in T:
                            diff = sum(self.full_home(i, rr) for rr in rng) - sum(self.full_away(i, rr) for rr in rng)
                            m.Add(diff <= 1)
                            m.Add(diff >= -1)

        self.obj_kind = None
        if objective == "auto":
            if "K23" in sc and inst.previous:
                objective = "changes"
            elif sc & {"K3", "K5", "L5"}:
                objective = "breaks"
            else:
                objective = None
        if objective == "changes":
            prev = {(r, self.idx[h], self.idx[a]) for r, h, a in inst.previous}
            changes = sum(1 - x[i, j, r] for (r, i, j) in prev if r >= inst.played)
            m.Minimize(changes)
            self.obj_kind = "changes"
        elif objective == "breaks":
            m.Minimize(total_breaks)
            self.obj_kind = "breaks"

    def meet_lit(self, i, j, rr):
        """Boolean literal: i and j meet in leg-round rr % L (cached)."""
        key = (min(i, j), max(i, j), rr % self.inst.L)
        if key not in self._ml:
            v = self.m.NewBoolVar(f"m{key}")
            self.m.Add(v == self.meet(key[0], key[1], key[2]))
            self._ml[key] = v
        return self._ml[key]

    def _sep_clause(self, a, b, c, d, r1, r2, cid):
        self.add_clause([self.meet_lit(a, b, r1).Not(), self.meet_lit(c, d, r2).Not()], cid)

    # -- extraction
    def extract_from(self, xs) -> list:
        inst, L = self.inst, self.inst.L
        out = []
        for (i, j, r) in xs:
            out.append({"round": r + 1, "home": inst.teams[i], "away": inst.teams[j]})
            if inst.legs == 2:
                out.append({"round": r + 1 + L, "home": inst.teams[j], "away": inst.teams[i]})
        out.sort(key=lambda z: (z["round"], z["home"]))
        return out

    def extract(self, solver) -> list:
        inst = self.inst
        L, R = inst.L, inst.R
        out = []
        for (i, j, r), v in self.x.items():
            if solver.BooleanValue(v):
                out.append({"round": r + 1, "home": inst.teams[i], "away": inst.teams[j]})
                if inst.legs == 2:
                    out.append({"round": r + 1 + L, "home": inst.teams[j], "away": inst.teams[i]})
        out.sort(key=lambda z: (z["round"], z["home"]))
        return out


# ----------------------------------------------------------------------------- io
def write_json_atomic(path, obj):
    d = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(d, f".{os.path.basename(path)}.tmp{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


class Saver(cp_model.CpSolverSolutionCallback):
    """Writes every improved solution immediately (the file on disk counts at the deadline)."""

    def __init__(self, model: Model, path, log=False):
        super().__init__()
        self.model, self.path, self.log = model, path, log
        self.count = 0
        self.last = 0.0

    def on_solution_callback(self):
        self.count += 1
        self.best_x = {k for k, v in self.model.x.items() if self.BooleanValue(v)}
        matches = self.model.extract(self)
        write_json_atomic(self.path, {"status": "FEASIBLE", "matches": matches})
        if self.log:
            print(f"[{time.time() - T0:5.1f}s] solution {self.count} obj={self.ObjectiveValue() if self.model.obj_kind else '-'}",
                  file=sys.stderr)


def solver_params(limit, workers=2, seed=0, hint=False):
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = max(0.2, limit)
    s.parameters.num_workers = workers
    s.parameters.random_seed = seed
    if hint:
        s.parameters.repair_hint = True
        s.parameters.hint_conflict_limit = 50000
    return s


# ----------------------------------------------------------------------------- LNS (K23)
def lns_changes(mod: Model, saver: Saver, out_path, deadline, log=False):
    """Team-neighbourhood LNS for 'fewest changed matches'.

    Stage A repairs the previous schedule: only teams touched by violated conditions are free, all other
    matches stay as before; the free set grows until the sub-problem is feasible.
    Stage B improves the incumbent by freeing a few random teams at a time."""
    import random
    inst = mod.inst
    rng = random.Random(1)
    T = list(range(inst.n))
    prev = {(r, mod.idx[h], mod.idx[a]) for r, h, a in inst.previous}
    prev_x = {(i, j, r) for (r, i, j) in prev}
    best = set(saver.best_x)

    def cost(xs):
        return sum(1 for (r, i, j) in prev if r >= inst.played and (i, j, r) not in xs)

    best_cost = cost(best)

    def sub_solve(F, base, limit):
        sub = mod.m.Clone()
        for (i, j, r), v in mod.x.items():
            if i not in F and j not in F:
                sub.Add(sub.GetBoolVarFromProtoIndex(v.Index()) == (1 if (i, j, r) in base else 0))
        sub.ClearHints()
        for (i, j, r), v in mod.x.items():
            sub.AddHint(sub.GetBoolVarFromProtoIndex(v.Index()), 1 if (i, j, r) in base else 0)
        s = solver_params(limit, workers=2)
        cb = Saver_sub(mod, sub)
        s.Solve(sub, cb)
        return cb.xs

    def violated_teams():
        # teams touched by a condition that the previous schedule breaks (cheap check via 1-match model)
        F = set()
        pv = {}
        for (r, i, j) in prev:
            pv[(i, j)] = r
        def rnd(a, b):
            return pv.get((a, b), pv.get((b, a)))
        for p in inst.tv:
            a, b = mod.idx[p["teams"][0]], mod.idx[p["teams"][1]]
            ok = rnd(a, b) == p["round"] - 1
            if ok and p.get("home"):
                ok = (p["round"] - 1, mod.idx[p["home"]], b if mod.idx[p["home"]] == a else a) in prev
            if not ok:
                F |= {a, b}
        for z in inst.h_forb:
            t = mod.idx[z["team"]]
            if any((r - 1, t, j) in prev for r in z["rounds"] for j in T):
                F.add(t)
        for z in inst.h_req:
            t = mod.idx[z["team"]]
            if any(not any((r - 1, t, j) in prev for j in T) for r in z["rounds"]):
                F.add(t)
        for f in inst.f_match:
            a, b = (mod.idx[t] for t in f["teams"])
            if rnd(a, b) is not None and rnd(a, b) + 1 in f["rounds"]:
                F |= {a, b}
        home_in = {}
        for (r, i, j) in prev:
            home_in.setdefault(r, set()).add(i)
        for sp in inst.sec_pairs:
            a, b = (mod.idx[t] for t in sp["teams"])
            if any(a in h and b in h for h in home_in.values()):
                F |= {a, b}
        for g in inst.groups:
            ts = {mod.idx[t] for t in g["teams"]}
            if any(len(ts & h) > g["max_home"] for h in home_in.values()):
                F |= ts
        for sm in inst.sep:
            (a, b), (c, d) = ([mod.idx[t] for t in pr] for pr in sm["matches"])
            r1, r2 = rnd(a, b), rnd(c, d)
            if r1 is not None and r2 is not None and abs(r1 - r2) < sm["min_gap"]:
                F |= {a, b, c, d}
        return F

    it = 0
    F = violated_teams() or set(rng.sample(T, 4))
    stageA = True
    while time.time() < deadline - 0.8 and best_cost > 0:
        it += 1
        lim = min(2.5, deadline - time.time() - 0.5)
        if stageA:
            xs = sub_solve(F, prev_x, lim)
            if log:
                print(f"[{time.time() - T0:5.1f}s] stage A |F|={len(F)} -> {'ok' if xs is not None else 'none'}", file=sys.stderr)
            if xs is None:
                F |= set(rng.sample([t for t in T if t not in F] or T, min(2, len(T) - len(F))))
                continue
            stageA = False
        else:
            k = rng.choice([3, 4, 5])
            changed = {i for (r, i, j) in prev if r >= inst.played and (i, j, r) not in best} | \
                      {j for (r, i, j) in prev if r >= inst.played and (i, j, r) not in best}
            pool = list(changed) if changed and rng.random() < 0.7 else T
            F = set(rng.sample(pool, min(k, len(pool))))
            if rng.random() < 0.5:
                F |= set(rng.sample(T, 2))
            xs = sub_solve(F, best, lim)
        if xs is not None:
            c = cost(xs)
            if c < best_cost:
                best, best_cost = xs, c
                write_json_atomic(out_path, {"status": "FEASIBLE", "matches": mod.extract_from(best)})
                if log:
                    print(f"[{time.time() - T0:5.1f}s] LNS it={it} changes={c}", file=sys.stderr)


class Saver_sub(cp_model.CpSolverSolutionCallback):
    def __init__(self, mod, sub):
        super().__init__()
        self.mod, self.xs = mod, None

    def on_solution_callback(self):
        # the sub-model is a clone, so variable indices are identical to the original's
        self.xs = {k for k, v in self.mod.x.items() if self.BooleanValue(v)}


# ----------------------------------------------------------------------------- conflicts
def explain(inst: Inst, deadline, log=False):
    """Core of contradictory condition ids; deletion filter for irreducibility."""
    mod = Model(inst, use_assumptions=True, soft=False, objective=None)
    ids = list(mod.lit)
    if not ids:
        return []

    def infeasible_without(drop: set, limit):
        mod.m.ClearAssumptions()
        mod.m.AddAssumptions([mod.lit[c] for c in ids if c not in drop])
        s = solver_params(limit)
        st = s.Solve(mod.m)
        return st, s

    st, s = infeasible_without(set(), max(1.0, deadline - time.time()))
    if st != cp_model.INFEASIBLE:
        return None
    core = [c for c in ids if mod.lit[c].Index() in set(s.SufficientAssumptionsForInfeasibility())]
    if not core:
        core = ids
    # deletion filter: drop each member; keep it dropped if still infeasible
    keep = list(core)
    for c in list(core):
        if time.time() > deadline - 0.3:
            break
        trial = [k for k in keep if k != c]
        drop = set(ids) - set(trial)
        mod.m.ClearAssumptions()
        mod.m.AddAssumptions([mod.lit[k] for k in trial])
        s2 = solver_params(min(2.0, max(0.3, deadline - time.time() - 0.2)))
        st2 = s2.Solve(mod.m)
        if st2 == cp_model.INFEASIBLE:
            core2 = {mod.lit[k].Index() for k in trial}
            suf = set(s2.SufficientAssumptionsForInfeasibility())
            keep = [k for k in trial if mod.lit[k].Index() in suf] or trial
    return keep


# ----------------------------------------------------------------------------- main
def default_budget(inst: Inst):
    """Time limits from the card: 10 s for 8 teams, 20 s for K3/K4/K23, 60 s for the other 16-team tests.
    Budgets leave room for interpreter start-up and (in the API) transmission."""
    if inst.n <= 8:
        return 7.0
    if set(inst.scored) & {"K3", "K4", "K23"} or inst.mode == "in_season" or inst.odd or inst.n > 16:
        return 17.0
    return 50.0


def run(inst_raw, out_path, budget=None, log=False):
    inst = parse(inst_raw)
    if inst.odd and not inst.allow_byes:
        write_json_atomic(out_path, {"status": "INVALID_INPUT", "reason": "H1: odd number of teams without allow_byes"})
        return
    budget = budget or default_budget(inst)
    deadline = T0 + budget
    sc = set(inst.scored)
    has_soft = bool(sc & {"K6", "K7", "K8"})

    attempts = [True, False] if has_soft else [False]
    for k, soft in enumerate(attempts):
        remaining = deadline - time.time()
        if remaining < 0.3:
            break
        share = remaining * (0.55 if (soft and len(attempts) > 1) else 1.0)
        mod = Model(inst, use_assumptions=False, soft=soft)
        if mod.obj_kind == "changes":
            share = min(share, 3.0)  # then large-neighbourhood search over rounds
        saver = Saver(mod, out_path, log)
        s = solver_params(share, hint=bool(inst.previous))
        st = s.Solve(mod.m, saver)
        if log:
            print(f"[{time.time() - T0:5.1f}s] attempt soft={soft} status={s.StatusName(st)} sols={saver.count}", file=sys.stderr)
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE) and saver.count:
            if mod.obj_kind == "changes" and st == cp_model.FEASIBLE and time.time() < deadline - 1.5:
                lns_changes(mod, saver, out_path, deadline, log)
            return
        if st == cp_model.INFEASIBLE and not soft:
            conflict = explain(inst, deadline, log)
            res = {"status": "INFEASIBLE_PROVEN", "conflict": conflict or []}
            write_json_atomic(out_path, res)
            return
        if st == cp_model.INFEASIBLE and soft:
            continue  # soft conditions impossible, fall back to hard-only model
    if not os.path.exists(out_path):
        write_json_atomic(out_path, {"status": "UNKNOWN"})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--time-limit", type=float)
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args(argv)
    with open(a.input, encoding="utf-8") as f:
        raw = json.load(f)
    if os.path.exists(a.output):
        os.remove(a.output)
    run(raw, a.output, a.time_limit, a.verbose)
    return 0


if __name__ == "__main__":
    sys.exit(main())