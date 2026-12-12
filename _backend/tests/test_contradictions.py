"""Conflict reports: the reported set must be contradictory AND irreducible (K19/K20)."""
import copy

import pytest

from conftest import base

FIELDS = ("tv_picks", "security_pairs", "home_forbidden", "home_required", "forbidden_match",
          "separated_matches", "security_groups")


def without(raw, cid):
    r = copy.deepcopy(raw)
    for f in FIELDS:
        if f in r:
            r[f] = [it for it in r[f] if it["id"] != cid]
    return r


CASES = {
    "two_picks_same_team": (
        base(8, tv_picks=[{"id": "TV1", "round": 1, "teams": ["Legia", "Wisla"]},
                          {"id": "TV2", "round": 1, "teams": ["Legia", "Lech"]},
                          {"id": "TV3", "round": 4, "teams": ["Rakow", "Pogon"]}]),
        {"TV1", "TV2"}),
    "pair_both_required_home": (
        base(8, security_pairs=[{"id": "B1", "teams": ["Legia", "Polonia"]}, {"id": "B2", "teams": ["Lech", "Rakow"]}],
             home_required=[{"id": "N1", "team": "Legia", "rounds": [3]}, {"id": "N2", "team": "Polonia", "rounds": [3]}]),
        {"B1", "N1", "N2"}),
    "streak_chain": (
        base(8, max_streak=2, home_required=[{"id": "N1", "team": "Legia", "rounds": [1, 2, 3]}]),
        {"N1"}),
}


@pytest.mark.parametrize("name", CASES)
def test_conflict_is_exactly_the_contradiction_and_irreducible(solve_fn, name):
    raw, expected = CASES[name]
    res = solve_fn(raw, 8.0)
    assert res["status"] == "INFEASIBLE_PROVEN"
    conflict = {c for c in res["conflict"] if c in {i["id"] for f in FIELDS for i in raw.get(f, [])}}
    assert conflict == expected
    for cid in conflict:  # irreducible: dropping any member makes the instance feasible
        assert solve_fn(without(raw, cid), 6.0)["status"] == "FEASIBLE", cid
