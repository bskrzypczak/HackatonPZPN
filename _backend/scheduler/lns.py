"""Large neighbourhood search for K23 (fewest changed matches).

Stage A repairs the previous schedule: only teams touched by conditions it violates are free,
all other matches stay as before; the free set grows until the sub-problem is feasible.
Stage B improves the incumbent by freeing a few random teams at a time."""
from __future__ import annotations

import random
import sys
import time

from . import clock
from .model import Model
from .search import Saver, SubSaver, solver_params, write_schedule


def violated_teams(mo: Model, prev) -> set:
    """Teams touched by a condition that the previous schedule breaks."""
    inst, idx = mo.inst, mo.idx
    T = range(inst.n)
    pv = {(i, j): r for (r, i, j) in prev}

    def rnd(a, b):
        return pv.get((a, b), pv.get((b, a)))

    home_in: dict = {}
    for (r, i, j) in prev:
        home_in.setdefault(r, set()).add(i)
    F: set = set()
    hot: set = set()  # rounds touched by the violated conditions (used to grow the repair set)
    for p in inst.tv:
        a, b = idx[p["teams"][0]], idx[p["teams"][1]]
        ok = rnd(a, b) == p["round"] - 1
        if ok and p.get("home"):
            h = idx[p["home"]]
            ok = (p["round"] - 1, h, b if h == a else a) in prev
        if not ok:
            F |= {a, b}
            hot.add(p["round"] - 1)
            if rnd(a, b) is not None:
                hot.add(rnd(a, b))
    for z in inst.h_forb:
        t = idx[z["team"]]
        if any((r - 1, t, j) in prev for r in z["rounds"] for j in T):
            F.add(t)
            hot |= {r - 1 for r in z["rounds"]}
    for z in inst.h_req:
        t = idx[z["team"]]
        if any(not any((r - 1, t, j) in prev for j in T) for r in z["rounds"]):
            F.add(t)
    for f in inst.f_match:
        a, b = (idx[t] for t in f["teams"])
        if rnd(a, b) is not None and rnd(a, b) + 1 in f["rounds"]:
            F |= {a, b}
    for sp in inst.sec_pairs:
        a, b = (idx[t] for t in sp["teams"])
        if any(a in h and b in h for h in home_in.values()):
            F |= {a, b}
    for g in inst.groups:
        ts = {idx[t] for t in g["teams"]}
        if any(len(ts & h) > g["max_home"] for h in home_in.values()):
            F |= ts
    for sm in inst.sep:
        (a, b), (c, d) = ([idx[t] for t in pr] for pr in sm["matches"])
        r1, r2 = rnd(a, b), rnd(c, d)
        if r1 is not None and r2 is not None and abs(r1 - r2) < sm["min_gap"]:
            F |= {a, b, c, d}
            hot |= {r1, r2}
    violated_teams.hot = hot
    return F


def lns_changes(mod: Model, saver: Saver, out_path, deadline, log=False):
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
        cb = SubSaver(mod)
        s.Solve(sub, cb)
        return cb.xs

    it = 0
    F0 = violated_teams(mod, prev) or set(rng.sample(T, 4))
    hot = getattr(violated_teams, "hot", set())
    opp = {}  # opponents of each team in the previous schedule, by round
    for (r, i, j) in prev:
        opp.setdefault(i, {})[r] = j
        opp.setdefault(j, {})[r] = i

    def grow(F, k):
        """Add k teams: first opponents of F in the conflict rounds (the matches that have to move)."""
        cand = [opp[t][r] for t in F for r in sorted(hot) if r in opp.get(t, {}) and opp[t][r] not in F]
        rng.shuffle(cand)
        out = set(F)
        for c in cand:
            if len(out) >= len(F) + k:
                break
            out.add(c)
        rest = [t for t in T if t not in out]
        while len(out) < min(len(T), len(F) + k) and rest:
            out.add(rest.pop(rng.randrange(len(rest))))
        return out

    F = set(F0)
    stage_a, repairs = True, 0
    while time.time() < deadline - 0.8 and best_cost > 0:
        it += 1
        lim = min(2.5, deadline - time.time() - 0.5)
        if stage_a:
            xs = sub_solve(F, prev_x, lim)
            if log:
                print(f"[{clock.elapsed():5.1f}s] stage A |F|={len(F)} -> {'ok' if xs is not None else 'none'}", file=sys.stderr)
            if xs is None:
                F = grow(F, 2)
                continue
            repairs += 1
            # a few more repairs of the same size with other teams; the best one starts stage B
            if repairs < 3:
                if xs is not None and cost(xs) < best_cost:
                    best, best_cost = xs, cost(xs)
                    write_schedule(out_path, mod, best)
                    if log:
                        print(f"[{clock.elapsed():5.1f}s] repair {repairs} changes={best_cost}", file=sys.stderr)
                F = grow(F0, max(0, len(F) - len(F0)))
                continue
            stage_a = False
        else:
            changed = {i for (r, i, j) in prev if r >= inst.played and (i, j, r) not in best} | \
                      {j for (r, i, j) in prev if r >= inst.played and (i, j, r) not in best}
            pool = list(changed) if changed and rng.random() < 0.7 else T
            F = set(rng.sample(pool, min(rng.choice([3, 4, 5]), len(pool))))
            if rng.random() < 0.5:
                F |= set(rng.sample(T, 2))
            xs = sub_solve(F, best, lim)
        if xs is not None and cost(xs) < best_cost:
            best, best_cost = xs, cost(xs)
            write_schedule(out_path, mod, best)
            if log:
                print(f"[{clock.elapsed():5.1f}s] LNS it={it} changes={best_cost}", file=sys.stderr)