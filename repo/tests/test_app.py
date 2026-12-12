"""Operator app: condition descriptions and the solve endpoint logic (no HTTP server needed)."""
import app
from conftest import base


def test_descriptions_are_human_readable():
    raw = base(8, tv_picks=[{"id": "TV1", "round": 3, "teams": ["Legia", "Wisla"], "home": "Wisla"}],
               security_pairs=[{"id": "B1", "teams": ["Legia", "Polonia"]}])
    d = app.describe_conditions(raw)
    assert "Legia – Wisla w kolejce 3" in d["TV1"] and "gospodarz: Wisla" in d["TV1"]
    assert "nie mogą grać u siebie" in d["B1"]


def test_solve_request_feasible_and_conflict():
    ok = app.solve_request(base(8))
    assert ok["status"] == "FEASIBLE" and len(ok["matches"]) == 28
    bad = app.solve_request(base(8, tv_picks=[{"id": "A", "round": 1, "teams": ["Legia", "Wisla"]},
                                              {"id": "B", "round": 1, "teams": ["Legia", "Lech"]}]))
    assert bad["status"] == "INFEASIBLE_PROVEN" and set(bad["conflict"]) == {"A", "B"}
    assert set(bad["conditions"]) == {"A", "B"}


def test_odd_league_is_accepted_by_the_app():
    assert app.solve_request(base(9))["status"] == "FEASIBLE"


def test_basic_and_pro_modes():
    basic = app.solve_request(base(8, legs=1))
    assert basic["mode"] == "basic"
    assert basic["legs"] == 1

    pro = app.solve_request(base(8, legs=1, mode="pro"))
    assert pro["mode"] == "pro"
    assert pro["legs"] == 2
    assert len(pro["matches"]) == 56
    autumn = {(m["home"], m["away"]) for m in pro["matches"] if m["round"] <= 7}
    spring = {(m["home"], m["away"]) for m in pro["matches"] if m["round"] > 7}
    assert all((away, home) in spring for home, away in autumn)
