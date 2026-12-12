"""Random feasible instances: build a valid schedule first (circle method, random labelling and
orientation), then derive conditions that this schedule satisfies. Seeded, so reproducible."""
import random

from conftest import teams as team_names


def circle_rounds(m):
    """1-factorization of K_m (m even): round r pairs positions i, j with i + j = r (mod m-1); position m-1 is fixed."""
    rounds = []
    for r in range(m - 1):
        pairs = []
        for i in range(m - 1):
            j = (r - i) % (m - 1)
            if i < j:
                pairs.append((i, j))
            elif i == j:
                pairs.append((i, m - 1))
        rounds.append(pairs)
    return rounds


def _streak_ok(seq, limit):
    run, last = 0, None
    for v in seq:
        run = run + 1 if (v is not None and v == last) else (1 if v is not None else 0)
        last = v
        if run > limit:
            return False
    return True


def make_schedule(rng, n, legs, limit=3):
    """Returns (teams, matches[(round0, home, away)], byes) for a random valid schedule."""
    m = n + (n % 2)
    names = team_names(n)
    for _ in range(500):
        labels = names + (["__bye__"] if n % 2 else [])
        rng.shuffle(labels)
        leg1 = []
        for r, pairs in enumerate(circle_rounds(m)):
            for (i, j) in pairs:
                a, b = labels[i], labels[j]
                if "__bye__" in (a, b):
                    continue
                leg1.append((r, a, b) if rng.random() < 0.5 else (r, b, a))
        L = m - 1
        full = list(leg1)
        if legs == 2:
            full += [(r + L, b, a) for (r, a, b) in leg1]
        seq = {t: [None] * (L * legs) for t in names}
        for r, h, a in full:
            seq[h][r], seq[a][r] = "H", "A"
        if all(_streak_ok(s, limit) for s in seq.values()):
            return names, full
    raise RuntimeError("no valid random schedule found")


def make_instance(seed, n=8, legs=1):
    rng = random.Random(seed)
    names, full = make_schedule(rng, n, legs)
    R = max(r for r, _, _ in full) + 1
    L = R // legs
    venue = {t: {} for t in names}
    for r, h, a in full:
        venue[h][r], venue[a][r] = "H", "A"
    where = {frozenset((h, a)): [] for _, h, a in full}
    for r, h, a in full:
        where[frozenset((h, a))].append(r)
    raw = {"schema_version": "1.0", "teams": names, "legs": legs}
    if n % 2:
        raw["allow_byes"] = True
    sample = rng.sample(full, min(len(full), 6))
    raw["tv_picks"] = []
    for k, (r, h, a) in enumerate(sample):
        pick = {"id": f"TV{k}", "round": r + 1, "teams": [h, a]}
        if rng.random() < 0.5:
            pick["home"] = h
        raw["tv_picks"].append(pick)
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]
             if all(not (venue[a].get(r) == "H" and venue[b].get(r) == "H") for r in range(R))]
    rng.shuffle(pairs)
    used, sec = set(), []
    for a, b in pairs:
        if a not in used and b not in used and len(sec) < 2:
            sec.append({"id": f"B{len(sec)}", "teams": [a, b]})
            used |= {a, b}
    raw["security_pairs"] = sec
    forb = [{"id": f"Z{k}", "team": t, "rounds": [r + 1]}
            for k, (t, r) in enumerate((t, r) for t in names for r in range(R) if venue[t].get(r) != "H")
            if rng.random() < 0.08]
    raw["home_forbidden"] = forb[:4]
    req = [{"id": f"N{k}", "team": t, "rounds": [r + 1]}
           for k, (t, r) in enumerate((t, r) for t in names for r in range(R) if venue[t].get(r) == "H")
           if rng.random() < 0.06]
    raw["home_required"] = req[:3]
    return raw
