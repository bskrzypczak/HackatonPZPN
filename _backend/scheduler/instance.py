"""Input parsing: raw JSON dict -> Inst."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Inst:
    raw: dict
    teams: list
    legs: int = 1
    allow_byes: bool = False
    max_streak: int = 3
    max_breaks_per_team: int | None = None
    scored: list = field(default_factory=list)
    mode: str | None = None
    played: int = 0
    previous: list = field(default_factory=list)  # (round0, home, away)
    tv: list = field(default_factory=list)
    sec_pairs: list = field(default_factory=list)
    h_forb: list = field(default_factory=list)
    h_req: list = field(default_factory=list)
    f_match: list = field(default_factory=list)
    sep: list = field(default_factory=list)
    groups: list = field(default_factory=list)
    home_wishes: list = field(default_factory=list)
    showcase_rounds: list = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.teams)

    @property
    def odd(self) -> bool:
        return self.n % 2 == 1

    @property
    def L(self) -> int:
        """Rounds per leg: N-1 for even leagues, N for odd ones (one team pauses per round)."""
        return self.n if self.odd else self.n - 1

    @property
    def R(self) -> int:
        return self.legs * self.L


def parse(d: dict) -> Inst:
    inst = Inst(raw=d, teams=list(d["teams"]), legs=d.get("legs", 1), allow_byes=bool(d.get("allow_byes", False)))
    inst.max_streak = d.get("max_streak", 3)
    inst.max_breaks_per_team = d.get("max_breaks_per_team")
    inst.scored = list(d.get("scored", []))
    inst.mode = d.get("mode")
    inst.tv = list(d.get("tv_picks", [])) + list(d.get("new_tv_picks", []))
    inst.sec_pairs = list(d.get("security_pairs", []))
    inst.h_forb = list(d.get("home_forbidden", []))
    inst.h_req = list(d.get("home_required", []))
    inst.f_match = list(d.get("forbidden_match", []))
    inst.sep = list(d.get("separated_matches", []))
    inst.groups = list(d.get("security_groups", []))
    inst.home_wishes = list(d.get("pro_home_wishes", []))
    inst.showcase_rounds = list(d.get("pro_showcase_rounds", []))
    if inst.mode == "in_season":
        inst.played = int(d.get("played_rounds", 0))
        inst.previous = [(m["round"] - 1, m["home"], m["away"]) for m in d.get("previous_schedule", [])]
    return inst
