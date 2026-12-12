"""Shows that the tests catch real bugs: remove a rule and the same instance becomes invalid."""
from conftest import base, solve, verdict


def test_removing_security_rule_is_detected(tmp_path, monkeypatch):
    from scheduler import rules

    # both teams of the pair are forced to host in round 3 - only legal if the security rule is missing
    raw = base(8, security_pairs=[{"id": "B1", "teams": ["Legia", "Polonia"]}],
               home_required=[{"id": "N1", "team": "Legia", "rounds": [3]}, {"id": "N2", "team": "Polonia", "rounds": [3]}])
    assert solve(raw, tmp_path, 5.0)["status"] == "INFEASIBLE_PROVEN"  # correct behaviour

    monkeypatch.setattr(rules, "HARD_RULES", [r for r in rules.HARD_RULES if r.__name__ != "security_pairs"])
    res = solve(raw, tmp_path, 5.0)  # the bug: the rule is gone
    assert res["status"] == "FEASIBLE"
    rep = verdict(raw, res)
    assert rep["verdict"] == "FAIL" and any(e.startswith("H5") for e in rep["errors"])
