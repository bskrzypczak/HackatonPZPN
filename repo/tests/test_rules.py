"""One test per rule: the solver must return a schedule that the jury validator accepts, and the
rule's effect must be visible in it. A deliberately contradictory instance must be proven infeasible."""
from collections import defaultdict

from conftest import base, solve, verdict


def hosts(result):
    by_round = defaultdict(set)
    for m in result["matches"]:
        by_round[m["round"]].add(m["home"])
    return by_round


def meets(result, a, b):
    return [m for m in result["matches"] if {m["home"], m["away"]} == {a, b}]


def assert_valid(raw, res):
    assert res["status"] == "FEASIBLE", res
    rep = verdict(raw, res)
    assert rep["verdict"] == "PASS", rep["errors"]


def test_plain_league_8_teams(solve_fn):
    raw = base(8)
    res = solve_fn(raw)
    assert_valid(raw, res)
    assert len(res["matches"]) == 28


def test_tv_pick_round_and_host(solve_fn):
    raw = base(8, tv_picks=[{"id": "TV1", "round": 3, "teams": ["Legia", "Wisla"], "home": "Wisla"}])
    res = solve_fn(raw)
    assert_valid(raw, res)
    (m,) = meets(res, "Legia", "Wisla")
    assert (m["round"], m["home"]) == (3, "Wisla")


def test_security_pair_never_both_home(solve_fn):
    raw = base(8, security_pairs=[{"id": "B1", "teams": ["Legia", "Polonia"]}])
    res = solve_fn(raw)
    assert_valid(raw, res)
    assert all(not {"Legia", "Polonia"} <= h for h in hosts(res).values())


def test_security_group_limit(solve_fn):
    raw = base(8, security_groups=[{"id": "G1", "teams": ["Legia", "Polonia", "Wisla"], "max_home": 1}])
    res = solve_fn(raw)
    assert_valid(raw, res)
    assert all(len({"Legia", "Polonia", "Wisla"} & h) <= 1 for h in hosts(res).values())


def test_max_streak_two(solve_fn):
    raw = base(8, max_streak=2)
    res = solve_fn(raw)
    assert_valid(raw, res)  # validator checks every run <= 2


def test_home_forbidden_and_required(solve_fn):
    raw = base(8, home_forbidden=[{"id": "Z1", "team": "Legia", "rounds": [1, 2]}],
               home_required=[{"id": "N1", "team": "Lech", "rounds": [3]}])
    res = solve_fn(raw)
    assert_valid(raw, res)
    h = hosts(res)
    assert "Legia" not in h[1] and "Legia" not in h[2] and "Lech" in h[3]


def test_forbidden_match(solve_fn):
    raw = base(8, forbidden_match=[{"id": "M1", "teams": ["Legia", "Polonia"], "rounds": [1, 2, 3]}])
    res = solve_fn(raw)
    assert_valid(raw, res)
    assert meets(res, "Legia", "Polonia")[0]["round"] > 3


def test_separated_matches_gap(solve_fn):
    raw = base(8, separated_matches=[{"id": "R1", "matches": [["Legia", "Lech"], ["Polonia", "Wisla"]], "min_gap": 4}])
    res = solve_fn(raw)
    assert_valid(raw, res)
    r1, r2 = meets(res, "Legia", "Lech")[0]["round"], meets(res, "Polonia", "Wisla")[0]["round"]
    assert abs(r1 - r2) >= 4


def test_two_legs_are_mirrored(solve_fn):
    raw = base(8, legs=2, tv_picks=[{"id": "TV1", "round": 10, "teams": ["Legia", "Wisla"], "home": "Legia"}])
    res = solve_fn(raw)
    assert_valid(raw, res)  # validator includes the MIRROR check
    assert len(res["matches"]) == 56
    first = {(m["round"], m["home"], m["away"]) for m in res["matches"] if m["round"] <= 7}
    assert (3, "Wisla", "Legia") in first  # spring host Legia => autumn host Wisla


def test_odd_league_with_pauses(solve_fn):
    raw = base(9, allow_byes=True)
    res = solve_fn(raw)
    assert_valid(raw, res)  # exactly one team pauses per round (H2), nobody twice
    assert len(res["matches"]) == 36


def test_scored_k6_k7_applied_when_possible(solve_fn):
    raw = base(8, scored=["K5", "K6"])
    res = solve_fn(raw)
    rep = verdict(raw, res, None)
    assert rep["verdict"] == "PASS"
    assert rep["breaks"] == 6  # n - 2, the known minimum


def test_contradiction_is_proven_infeasible(solve_fn):
    raw = base(8, tv_picks=[{"id": "TV1", "round": 1, "teams": ["Legia", "Wisla"]},
                            {"id": "TV2", "round": 1, "teams": ["Legia", "Lech"]}])
    res = solve_fn(raw)
    assert res["status"] == "INFEASIBLE_PROVEN"
    assert set(res["conflict"]) == {"TV1", "TV2"}
