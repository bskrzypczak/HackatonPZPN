"""Constructive search for even leagues: the circle-method schedule with the de Werra orientation has
the minimum number of breaks (m - 2 for one leg). It is invariant under relabelling the teams, so we
look for a labelling (teams -> positions) and a variant (round shift, reversal, home/away flip) that
satisfies every condition, using simulated annealing on the labelling.

This is a heuristic: failure proves nothing (the main CP-SAT model remains the only source of
INFEASIBLE_PROVEN). Success gives a schedule with the optimal number of breaks in milliseconds."""
from __future__ import annotations

import random
import time

from .instance import Inst


def base_template(m):
    """round_of[(a, b)] with a < b and first_home[(a, b)] (a is home) for the circle pairing."""
    L = m - 1
    rnd, first = {}, {}
    for r in range(L):
        for i in range(L):
            j = (r - i) % L
            if i < j:
                rnd[i, j] = r
                first[i, j] = (j - i) % 2 == 1  # de Werra-type orientation: m - 2 breaks
            elif i == j:
                rnd[i, m - 1] = r
                first[i, m - 1] = r % 2 == 0
    return rnd, first


class Variant:
    """One concrete leg-1 table: round_of[a][b] and a_home[a][b] for positions a != b (full season = mirror)."""

    def __init__(self, m, legs, shift, rev, flip):
        L = m - 1
        rnd0, first0 = base_template(m)
        self.m, self.L, self.legs = m, L, legs
        self.rnd = [[-1] * m for _ in range(m)]
        self.home = [[False] * m for _ in range(m)]  # home[a][b]: a is home against b in leg 1
        for (a, b), r in rnd0.items():
            r2 = (r + shift) % L
            if rev:
                r2 = L - 1 - r2
            h = first0[a, b] != flip
            self.rnd[a][b] = self.rnd[b][a] = r2
            self.home[a][b], self.home[b][a] = h, not h
        R = L * legs
        self.venue = [[None] * R for _ in range(m)]  # 'H' / 'A' per full round
        for a in range(m):
            for b in range(m):
                if a != b:
                    r = self.rnd[a][b]
                    self.venue[a][r] = "H" if self.home[a][b] else "A"
                    if legs == 2:
                        self.venue[a][r + L] = "A" if self.home[a][b] else "H"
        self.breaks = sum(1 for a in range(m) for r in range(1, R) if self.venue[a][r] == self.venue[a][r - 1])

    def max_streak(self):
        best = 0
        for row in self.venue:
            run = 0
            for k, v in enumerate(row):
                run = run + 1 if k and v == row[k - 1] else 1
                best = max(best, run)
        return best


def variants(m, legs, max_streak):
    L = m - 1
    out = [Variant(m, legs, s, rev, flip) for s in range(L) for rev in (False, True) for flip in (False, True)]
    out = [v for v in out if v.max_streak() <= max_streak]
    if not out:
        return []
    lo = min(v.breaks for v in out)
    return [v for v in out if v.breaks == lo]


def conditions_cost(inst: Inst, idx, v: Variant, pos):
    """Number of violated hard conditions for labelling pos (team index -> position)."""
    L, R = v.L, v.L * v.legs
    cost = 0
    for p in inst.tv:
        u, w = idx[p["teams"][0]], idx[p["teams"][1]]
        a, b = pos[u], pos[w]
        rr = p["round"] - 1
        r1 = v.rnd[a][b]
        if (rr % L) != r1:
            cost += 1
            continue
        if p.get("home"):
            u_home_leg1 = v.home[a][b]
            u_home = u_home_leg1 if rr < L else not u_home_leg1
            want_u = p["home"] == p["teams"][0]
            if u_home != want_u:
                cost += 1
    for sp in inst.sec_pairs:
        a, b = (pos[idx[t]] for t in sp["teams"])
        va, vb = v.venue[a], v.venue[b]
        cost += sum(1 for r in range(R) if va[r] == "H" and vb[r] == "H")
    for g in inst.groups:
        ps = [pos[idx[t]] for t in g["teams"]]
        for r in range(R):
            c = sum(1 for q in ps if v.venue[q][r] == "H")
            if c > g["max_home"]:
                cost += c - g["max_home"]
    for z in inst.h_forb:
        q = pos[idx[z["team"]]]
        cost += sum(1 for r in z["rounds"] if v.venue[q][r - 1] == "H")
    for z in inst.h_req:
        q = pos[idx[z["team"]]]
        cost += sum(1 for r in z["rounds"] if v.venue[q][r - 1] != "H")
    for f in inst.f_match:
        a, b = (pos[idx[t]] for t in f["teams"])
        r1 = v.rnd[a][b]
        occ = {r1} | ({r1 + L} if v.legs == 2 else set())
        cost += sum(1 for r in f["rounds"] if r - 1 in occ)
    for s in inst.sep:
        (a, b), (c, d) = ([pos[idx[t]] for t in pr] for pr in s["matches"])
        ra, rc = v.rnd[a][b], v.rnd[c][d]
        oa = [ra] + ([ra + L] if v.legs == 2 else [])
        oc = [rc] + ([rc + L] if v.legs == 2 else [])
        cost += sum(1 for x in oa for y in oc if abs(x - y) < s["min_gap"])
    return cost


def find_canonical(inst: Inst, deadline: float, log=None, seed=0):
    """Returns (set of leg-1 (i, j, r) with i home, breaks) or None."""
    n, m = inst.n, inst.n
    if n % 2 or inst.previous or inst.mode:
        return None
    rng = random.Random(seed)
    vs = variants(m, inst.legs, inst.max_streak)
    if not vs:
        return None
    idx = {t: i for i, t in enumerate(inst.teams)}
    tries = 0
    while time.time() < deadline:
        v = rng.choice(vs)
        pos = list(range(m))
        rng.shuffle(pos)
        cost = conditions_cost(inst, idx, v, pos)
        temp = 1.5
        for it in range(3000):
            if cost == 0:
                break
            a, b = rng.sample(range(m), 2)
            pos[a], pos[b] = pos[b], pos[a]
            c2 = conditions_cost(inst, idx, v, pos)
            if c2 <= cost or rng.random() < 2.718 ** ((cost - c2) / temp):
                cost = c2
            else:
                pos[a], pos[b] = pos[b], pos[a]
            temp = max(0.15, temp * 0.999)
        tries += 1
        if cost == 0:
            xs = set()
            for i in range(n):
                for j in range(n):
                    if i != j and v.home[pos[i]][pos[j]]:
                        xs.add((i, j, v.rnd[pos[i]][pos[j]]))
            if log:
                log(f"canonical labelling found after {tries} restarts, breaks={v.breaks}")
            return xs, v.breaks
    if log:
        log(f"canonical search failed ({tries} restarts)")
    return None
