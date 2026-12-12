"""Poprawki trybu PRO z notatki testerów: sędziowie nie kasują wyniku, sezon lustrzany z minimum 3n - 6
przerw, wspólna godzina ostatniej kolejki i limit jednego meczu u siebie w mieście danego dnia."""
import json
import time

from scheduler import cli
from scheduler.instance import parse
from scheduler.patterns import fit_mirrored_patterns
from scheduler.referees import RefereeAssignmentTimeout
from scheduler.timeslots import assign_match_slots


def _full_breaks(xs, n, L):
    venue = {}
    for (i, j, r) in xs:
        venue[i, r], venue[j, r] = "H", "A"
        venue[i, r + L], venue[j, r + L] = "A", "H"
    return sum(1 for t in range(n) for r in range(1, 2 * L) if venue[t, r] == venue[t, r - 1])


def test_mirrored_season_reaches_3n_minus_6_breaks():
    n = 18
    inst = parse({"teams": [f"T{i}" for i in range(n)], "legs": 2})
    xs = fit_mirrored_patterns(inst, time.time() + 20)
    assert xs is not None
    assert _full_breaks(xs, n, n - 1) == 3 * n - 6


def _double_round_robin(names):
    rounds = [[(0, 1), (2, 3)], [(2, 0), (3, 1)], [(0, 3), (1, 2)]]
    out = []
    for r, pairs in enumerate(rounds):
        for h, a in pairs:
            out.append({"round": r + 1, "home": names[h], "away": names[a]})
            out.append({"round": r + 4, "home": names[a], "away": names[h]})
    return {"status": "FEASIBLE", "matches": out}


def _teams(names, **flags):
    return {"teams": [{"name": n, "city": f"Miasto {i}", **flags.get(n, {})} for i, n in enumerate(names)]}


def test_final_round_stake_matches_share_one_slot():
    names = ["A", "B", "C", "D"]
    teams = _teams(names, A={"championship_fight": True}, B={"championship_fight": True}, D={"relegation_fight": True})
    slots = {"slots": [{"day": "sat", "time": "15:00", "value": 2}, {"day": "sun", "time": "18:00", "value": 3}],
             "winter_months": [], "final_rounds_simultaneous": 1}
    result = assign_match_slots(_double_round_robin(names), teams, None, slots, time_limit=2)
    last = [m for m in result["matches"] if m["round"] == 6]
    assert len({(m["day"], m["time"]) for m in last}) == 1
    earlier = [m for m in result["matches"] if m["round"] == 5]
    assert len({(m["day"], m["time"]) for m in earlier}) == 2  # bez opcji: jeden mecz na slot


def test_one_home_match_per_city_and_day():
    names = ["A", "B", "C", "D"]
    teams = {"teams": [{"name": "A", "city": "Kraków"}, {"name": "B", "city": "Kraków"},
                       {"name": "C", "city": "Lublin"}, {"name": "D", "city": "Radom"}]}
    slots = {"slots": [{"day": "sat", "time": "15:00", "value": 2}, {"day": "sat", "time": "18:00", "value": 3},
                       {"day": "sun", "time": "18:00", "value": 3}], "winter_months": []}
    result = assign_match_slots(_double_round_robin(names), teams, None, slots, time_limit=2)
    city = {"A": "Kraków", "B": "Kraków", "C": "Lublin", "D": "Radom"}
    seen = {}
    for m in result["matches"]:
        key = (m["round"], m["day"], city[m["home"]])
        seen[key] = seen.get(key, 0) + 1
    assert max(seen.values()) == 1


def test_referee_timeout_keeps_the_schedule(tmp_path, monkeypatch):
    def too_slow(*args, **kwargs):
        raise RefereeAssignmentTimeout("Nie znaleziono przydziału sędziów w dostępnym limicie czasu.")

    monkeypatch.setattr(cli, "assign_referees", too_slow)
    monkeypatch.setattr(cli.clock, "T0", time.time())  # budżet liczy się od startu procesu
    names = ["A", "B", "C", "D"]
    teams = _teams(names)
    referees = {"referees": [{"id": "R1", "name": "Sędzia", "city": "Gdzie indziej", "rating": 80}]}
    out = tmp_path / "out.json"
    cli.run({"teams": names, "legs": 2}, str(out), budget=6, mode="pro", teams_data=teams, referees_data=referees)
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["status"] == "FEASIBLE"
    assert len(result["matches"]) == 12
    assert any("sędziowsk" in w for w in result.get("warnings", []))
