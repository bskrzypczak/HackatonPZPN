"""Rules of the league. To add a rule: write a function rule(model) and decorate it with
@hard_rule (always enforced) or @soft_rule (scored condition tried first, dropped if impossible).
Pass the condition's id to model.add / model.add_clause so it can appear in conflict reports.
Then add a test in tests/test_rules.py."""
from __future__ import annotations

HARD_RULES: list = []
SOFT_RULES: list = []


def hard_rule(fn):
    HARD_RULES.append(fn)
    return fn


def soft_rule(fn):
    SOFT_RULES.append(fn)
    return fn


# ----------------------------------------------------------------------------- hard rules
@hard_rule
def in_season_frozen(mo):
    """K23: rounds already played are frozen; the old schedule is the search hint."""
    inst, m, x = mo.inst, mo.m, mo.x
    if not inst.previous:
        return
    T, L = range(inst.n), inst.L
    prev = {(r, mo.idx[h], mo.idx[a]) for r, h, a in inst.previous}
    for (r, i, j) in prev:
        if r < inst.played:
            m.Add(x[i, j, r] == 1)
    for r in range(inst.played):
        for i in T:
            for j in T:
                if i != j and (r, i, j) not in prev:
                    m.Add(x[i, j, r] == 0)
    for i in T:
        for j in T:
            if i != j:
                for r in range(L):
                    m.AddHint(x[i, j, r], 1 if (r, i, j) in prev else 0)
    for i in T:
        for r in range(L):
            h = sum(1 for j in T if j != i and (r, i, j) in prev)
            a = sum(1 for j in T if j != i and (r, j, i) in prev)
            m.AddHint(mo.H[i, r], h)
            m.AddHint(mo.A[i, r], a)
            if inst.odd:
                m.AddHint(mo.bye[i, r], 1 - h - a)


@hard_rule
def tv_picks(mo):
    """H4: TV picks fix a match to a round and, optionally, to a host."""
    L = mo.inst.L
    for p in mo.inst.tv:
        u, v = mo.idx[p["teams"][0]], mo.idx[p["teams"][1]]
        rr = p["round"] - 1
        home = p.get("home")
        if home is None:
            mo.add(mo.meet_full(u, v, rr) == 1, p["id"])
        else:
            h, a = (u, v) if home == p["teams"][0] else (v, u)
            if rr >= L:  # leg 2 is the mirror: the host of leg 1 is the other team
                h, a = a, h
            mo.add(mo.x[h, a, rr % L] == 1, p["id"])


@hard_rule
def security_pairs(mo):
    """H5: the two teams of a pair are never both at home in the same round."""
    for sp in mo.inst.sec_pairs:
        a, b = (mo.idx[t] for t in sp["teams"])
        for rr in range(mo.inst.R):
            mo.add_clause([mo.full_home(a, rr).Not(), mo.full_home(b, rr).Not()], sp["id"])


@hard_rule
def security_groups(mo):
    """K17: at most max_home teams of the group at home in a round."""
    for g in mo.inst.groups:
        ts = [mo.idx[t] for t in g["teams"]]
        for rr in range(mo.inst.R):
            mo.add(sum(mo.full_home(t, rr) for t in ts) <= g["max_home"], g["id"])


@hard_rule
def home_forbidden(mo):
    """K13."""
    for z in mo.inst.h_forb:
        t = mo.idx[z["team"]]
        for r in z["rounds"]:
            mo.add(mo.full_home(t, r - 1) == 0, z["id"])


@hard_rule
def home_required(mo):
    """K14."""
    for z in mo.inst.h_req:
        t = mo.idx[z["team"]]
        for r in z["rounds"]:
            mo.add(mo.full_home(t, r - 1) == 1, z["id"])


@hard_rule
def forbidden_match(mo):
    """K15."""
    for f in mo.inst.f_match:
        a, b = (mo.idx[t] for t in f["teams"])
        for r in f["rounds"]:
            mo.add(mo.meet_full(a, b, r - 1) == 0, f["id"])


@hard_rule
def separated_matches(mo):
    """K16: two matches at least min_gap rounds apart (every occurrence, so also the mirror)."""
    R = mo.inst.R
    for s in mo.inst.sep:
        (a, b), (c, d) = ([mo.idx[t] for t in pr] for pr in s["matches"])
        for r1 in range(R):
            for r2 in range(R):
                if abs(r1 - r2) < s["min_gap"]:
                    mo.add_clause([mo.meet_lit(a, b, r1).Not(), mo.meet_lit(c, d, r2).Not()], s["id"])


@hard_rule
def max_streak(mo):
    """H6 / K18: at most max_streak home (or away) matches in a row; a pause interrupts."""
    S, R = mo.inst.max_streak, mo.inst.R
    for i in range(mo.inst.n):
        for s0 in range(R - S):
            mo.m.Add(sum(mo.full_home(i, rr) for rr in range(s0, s0 + S + 1)) <= S)
            mo.m.Add(sum(mo.full_away(i, rr) for rr in range(s0, s0 + S + 1)) <= S)


# ----------------------------------------------------------------------------- soft rules
@soft_rule
def k6_gentle_ends(mo):
    """K6: no break between rounds 1-2 and between the last two rounds."""
    if "K6" not in mo.inst.scored:
        return
    R = mo.inst.R
    for i in range(mo.inst.n):
        mo.m.Add(mo.brk[i, 1] == 0)
        mo.m.Add(mo.brk[i, R - 1] == 0)


@soft_rule
def k7_fairness(mo):
    """K7: no team has more than max_breaks_per_team breaks."""
    inst = mo.inst
    if "K7" not in inst.scored or inst.max_breaks_per_team is None:
        return
    for i in range(inst.n):
        mo.m.Add(sum(mo.brk[i, rr] for rr in range(1, inst.R)) <= inst.max_breaks_per_team)


@soft_rule
def k8_balance(mo):
    """K8: home - away within +-1 in each half of each leg."""
    inst = mo.inst
    if "K8" not in inst.scored:
        return
    L = inst.L
    half = L // 2
    for leg in range(inst.legs):
        for rng in (range(leg * L, leg * L + half), range(leg * L + half, (leg + 1) * L)):
            for i in range(inst.n):
                diff = sum(mo.full_home(i, rr) for rr in rng) - sum(mo.full_away(i, rr) for rr in rng)
                mo.m.Add(diff <= 1)
                mo.m.Add(diff >= -1)


# ----------------------------------------------------------------------------- objective
def set_objective(mo, objective: str = "auto"):
    """K23 -> fewest changed matches; K3/K5/L5 -> fewest breaks; otherwise pure feasibility."""
    inst = mo.inst
    sc = set(inst.scored)
    if objective == "auto":
        if "K23" in sc and inst.previous:
            objective = "changes"
        elif sc & {"K3", "K5", "L5"}:
            objective = "breaks"
        else:
            objective = None
    if objective == "changes":
        prev = {(r, mo.idx[h], mo.idx[a]) for r, h, a in inst.previous}
        mo.m.Minimize(sum(1 - mo.x[i, j, r] for (r, i, j) in prev if r >= inst.played))
        return "changes"
    if objective == "breaks":
        mo.m.Minimize(sum(mo.brk.values()))
        return "breaks"
    return None
