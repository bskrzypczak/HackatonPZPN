"""CP-SAT model: variables and the structural rules (H2, H3, byes, mirror, breaks).

Only leg 1 is modelled; leg 2 is its mirror (home and away swapped). A team that pauses (odd
leagues) has neither H nor A in that round, so a pause interrupts a streak and is not a break.

Conditions with an id are wired to an *enforcement literal* when use_assumptions=True, which
lets scheduler.explain extract a core of contradictory conditions. Add new rules in rules.py.
"""
from __future__ import annotations

from ortools.sat.python import cp_model

from .instance import Inst


class Model:
    def __init__(
        self,
        inst: Inst,
        use_assumptions: bool = False,
        soft: bool = True,
        objective: str = "auto",
        pro_data: dict | None = None,
        break_limit: int | None = None,
    ):
        from . import rules  # late import: rules register themselves in HARD_RULES / SOFT_RULES

        self.inst = inst
        self.pro_prepared = None
        if pro_data is not None:
            from .pro_objectives import prepare_pro_objectives

            self.pro_prepared = prepare_pro_objectives(pro_data)
        self.m = cp_model.CpModel()
        self.use_assumptions = use_assumptions
        self.lit: dict[str, cp_model.IntVar] = {}  # condition id -> enforcement literal
        self.idx = {t: i for i, t in enumerate(inst.teams)}
        self._ml: dict = {}
        self.obj_kind: str | None = None
        self._build_structure()
        for rule in rules.HARD_RULES:
            rule(self)
        if soft:
            for rule in rules.SOFT_RULES:
                rule(self)
        if objective == "pro" and self.pro_prepared is not None:
            from .pro_objectives import add_schedule_objective

            add_schedule_objective(self, self.pro_prepared, break_limit)
        else:
            self.obj_kind = rules.set_objective(self, objective)

    # ------------------------------------------------------------------ helpers for rules
    def enforce(self, cid):
        """Literals for OnlyEnforceIf (empty when the condition is always enforced)."""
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
        """Linear expression: i and j play each other in leg-round r (0..L-1)."""
        return self.x[i, j, r] + self.x[j, i, r]

    def meet_lit(self, i, j, rr):
        """Boolean literal: i and j meet in full round rr (cached; mirror folded into leg 1)."""
        key = (min(i, j), max(i, j), rr % self.inst.L)
        if key not in self._ml:
            v = self.m.NewBoolVar(f"m{key}")
            self.m.Add(v == self.meet(*key))
            self._ml[key] = v
        return self._ml[key]

    def meet_full(self, i, j, rr):
        return self.meet(i, j, rr % self.inst.L)

    def full_home(self, i, rr):
        """Literal: team i plays at home in full round rr (leg 2 mirrors leg 1)."""
        L = self.inst.L
        return self.H[i, rr] if rr < L else self.A[i, rr - L]

    def full_away(self, i, rr):
        L = self.inst.L
        return self.A[i, rr] if rr < L else self.H[i, rr - L]

    # ------------------------------------------------------------------ structure
    def _build_structure(self):
        inst, m = self.inst, self.m
        n, L, R = inst.n, inst.L, inst.R
        T = range(n)
        self.x = {(i, j, r): m.NewBoolVar(f"x{i}_{j}_{r}") for i in T for j in T if i != j for r in range(L)}
        x = self.x
        self.bye = {}
        if inst.odd:
            self.bye = {(i, r): m.NewBoolVar(f"b{i}_{r}") for i in T for r in range(L)}
        self.H, self.A = {}, {}
        for i in T:
            for r in range(L):
                self.H[i, r] = m.NewBoolVar(f"H{i}_{r}")
                self.A[i, r] = m.NewBoolVar(f"A{i}_{r}")
                m.Add(self.H[i, r] == sum(x[i, j, r] for j in T if j != i))
                m.Add(self.A[i, r] == sum(x[j, i, r] for j in T if j != i))
                if inst.odd:  # H2 with a pause
                    m.Add(self.H[i, r] + self.A[i, r] + self.bye[i, r] == 1)
                else:  # H2
                    m.Add(self.H[i, r] + self.A[i, r] == 1)
        for i in T:  # H3: each pair exactly once per leg
            for j in range(i + 1, n):
                m.Add(sum(x[i, j, r] + x[j, i, r] for r in range(L)) == 1)
        if inst.odd:  # each team pauses once per leg, one team per round
            for i in T:
                m.Add(sum(self.bye[i, r] for r in range(L)) == 1)
            for r in range(L):
                m.Add(sum(self.bye[i, r] for i in T) == 1)
        # breaks: two consecutive home (or away) matches; a pause resets
        self.brk = {}
        for i in T:
            for rr in range(1, R):
                b = m.NewBoolVar(f"k{i}_{rr}")
                m.Add(b >= self.full_home(i, rr - 1) + self.full_home(i, rr) - 1)
                m.Add(b >= self.full_away(i, rr - 1) + self.full_away(i, rr) - 1)
                self.brk[i, rr] = b

    # ------------------------------------------------------------------ extraction
    def matches_from(self, xs) -> list:
        """Schedule (list of match dicts, both legs) from a set of (i, j, r) true variables."""
        inst, L = self.inst, self.inst.L
        out = []
        for (i, j, r) in xs:
            match = {"round": r + 1, "home": inst.teams[i], "away": inst.teams[j]}
            if self.pro_prepared is not None:
                from .pro_objectives import attractiveness

                match["attractiveness"] = attractiveness(self.pro_prepared, inst.teams[i], inst.teams[j])
            out.append(match)
            if inst.legs == 2:
                mirror = {"round": r + 1 + L, "home": inst.teams[j], "away": inst.teams[i]}
                if self.pro_prepared is not None:
                    from .pro_objectives import attractiveness

                    mirror["attractiveness"] = attractiveness(self.pro_prepared, inst.teams[j], inst.teams[i])
                out.append(mirror)
        out.sort(key=lambda z: (z["round"], z["home"]))
        return out
