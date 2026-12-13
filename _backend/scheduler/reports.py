"""PRO schedule reports, match explanations, and calendar exports."""
from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from collections import defaultdict
from datetime import datetime, timezone

from .pro_objectives import DEFAULT_ATTRACTIVENESS


_EARTH_RADIUS_KM = 6371.0088
_CSV_FIELDS = ("round", "date", "time", "home", "away", "slot", "attractiveness", "referee")


def _team_data(teams_data: dict | None) -> dict[str, dict]:
    return {
        team["name"]: team
        for team in (teams_data or {}).get("teams", [])
        if isinstance(team, dict) and isinstance(team.get("name"), str)
    }


def _distance_one_way_km(first: dict, second: dict) -> float | None:
    if not all(
        isinstance(point.get(field), (int, float))
        for point in (first, second)
        for field in ("lat", "lon")
    ):
        return None
    lat1, lon1 = math.radians(first["lat"]), math.radians(first["lon"])
    lat2, lon2 = math.radians(second["lat"]), math.radians(second["lon"])
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    value = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, value)))


def _distance_km(first: dict, second: dict) -> int | None:
    one_way = _distance_one_way_km(first, second)
    return round(2 * one_way) if one_way is not None else None


def _clock_time(value: str | None, offset_minutes: int) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{2}:\d{2}", value):
        return None
    hours, minutes = map(int, value.split(":"))
    total = hours * 60 + minutes + offset_minutes
    day_offset, total = divmod(total, 24 * 60)
    label = f"{total // 60:02d}:{total % 60:02d}"
    if day_offset > 0:
        return f"{label} (+{day_offset} dzień)"
    if day_offset < 0:
        return f"{label} ({day_offset} dzień)"
    return label


def _average_attendance(team: dict) -> float | None:
    current = team.get("attendance_2026_27_so_far")
    if isinstance(current, (int, float)) and not isinstance(current, bool) and math.isfinite(current):
        return float(current)
    history = [
        value for value in (team.get("attendance") or {}).values()
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    ]
    return sum(history) / len(history) if history else None


def _estimated_away_supporters(home: dict, away: dict) -> int | None:
    capacity = home.get("capacity")
    attendance = _average_attendance(away)
    if (
        not isinstance(capacity, (int, float))
        or isinstance(capacity, bool)
        or not math.isfinite(capacity)
        or attendance is None
    ):
        return None
    estimate = min(0.05 * capacity, 0.10 * attendance)
    return int(math.floor(estimate / 50 + 0.5) * 50)


def _transport_row(
    *,
    recipient: str,
    kind: str,
    match: dict,
    home: dict,
    away: dict,
    origin: str,
    destination: str,
    arrival_offset: int | None,
    return_offset: int | None,
    outbound_window: tuple[int, int] | None = None,
    return_window: tuple[int, int] | None = None,
    notes: list[str] | None = None,
) -> dict:
    kickoff = match.get("time")
    row_notes = list(notes or [])
    if not match.get("date"):
        row_notes.append("Brak daty meczu.")
    if _clock_time(kickoff, 0) is None:
        row_notes.append("Brak poprawnej godziny meczu; nie wyliczono okien transportu.")
    if not home.get("stadium"):
        row_notes.append("Brak stadionu gospodarza w danych drużyn.")
    fan_estimate = _estimated_away_supporters(home, away)
    if fan_estimate is None:
        row_notes.append("Brak pojemności stadionu gospodarza lub danych frekwencji gości do oszacowania liczby kibiców.")

    def shifted(offset: int | None) -> str | None:
        return _clock_time(kickoff, offset) if offset is not None else None

    def window(offsets: tuple[int, int] | None) -> str | None:
        if offsets is None:
            return None
        start, end = (shifted(offset) for offset in offsets)
        return f"{start}–{end}" if start is not None and end is not None else None

    if kind == "pociąg":
        row_notes.append("Godziny konkretnych kursów do potwierdzenia w rozkładzie PKP Intercity.")
    return {
        "adresat": recipient,
        "rodzaj": kind,
        "data": match.get("date"),
        "mecz": f"{match.get('home', '')} – {match.get('away', '')}",
        "stadion": home.get("stadium"),
        "godzina_meczu": kickoff,
        "skad": origin,
        "dokad": destination,
        "przyjazd_najpozniej": shifted(arrival_offset),
        "powrot_najwczesniej": shifted(return_offset),
        "kursy_od": window(outbound_window),
        "kursy_do": window(return_window),
        "szacowana_liczba_kibicow_gosci": fan_estimate,
        "uwagi": "; ".join(dict.fromkeys(row_notes)),
    }


def _transport_requests(matches: list[dict], teams: dict[str, dict], threshold: float) -> list[dict]:
    requests = []
    for match in matches:
        score = match.get("attractiveness")
        if not isinstance(score, (int, float)) or not math.isfinite(score) or score < threshold:
            continue
        home, away = teams.get(match.get("home"), {}), teams.get(match.get("away"), {})
        home_city, away_city = home.get("city"), away.get("city")
        notes = []
        if not home_city:
            notes.append("Brak miasta gospodarza w danych drużyn.")
        if not away_city:
            notes.append("Brak miasta gości w danych drużyn.")

        one_way_distance = _distance_one_way_km(away, home)
        same_city = (
            isinstance(home_city, str)
            and isinstance(away_city, str)
            and home_city.strip().casefold() == away_city.strip().casefold()
        )
        if same_city or (one_way_distance is not None and one_way_distance < 50):
            pass
        else:
            train_notes = list(notes)
            if one_way_distance is None:
                train_notes.append("Nie sprawdzono progu 50 km: brak współrzędnych stadionów.")
            requests.append(_transport_row(
                recipient="PKP Intercity",
                kind="pociąg",
                match=match,
                home=home,
                away=away,
                origin=away_city or "",
                destination=home_city or "",
                arrival_offset=-150,
                return_offset=150,
                notes=train_notes,
            ))

        host_city = home_city or ""
        bus_origin = f"Dworzec kolejowy {host_city}".strip()
        requests.append(_transport_row(
            recipient=f"Komunikacja miejska {host_city}".strip(),
            kind="autobus",
            match=match,
            home=home,
            away=away,
            origin=bus_origin,
            destination=home.get("stadium") or "",
            arrival_offset=-30,
            return_offset=110,
            outbound_window=(-120, -30),
            return_window=(110, 170),
            notes=notes,
        ))
    return requests


def _slot_value(match: dict, timeslots_data: dict | None) -> int | None:
    if isinstance(match.get("slot_value"), (int, float)):
        return int(match["slot_value"])
    if not timeslots_data:
        return None
    values = [
        slot.get("value", 0)
        for slot in timeslots_data.get("slots", [])
        if slot.get("day") == match.get("day")
        and slot.get("time") == match.get("time")
    ]
    return int(max(values)) if values else None


def build_reports(
    schedule: dict,
    teams_data: dict | None = None,
    timeslots_data: dict | None = None,
) -> dict:
    """Return per-team fairness summaries and hit counts by round."""
    matches = schedule.get("matches", [])
    teams = _team_data(teams_data)
    rounds = sorted(
        {match["round"] for match in matches if isinstance(match.get("round"), int)}
    )
    threshold = float(
        (teams_data or {}).get("attractiveness", {}).get(
            "hit_threshold", DEFAULT_ATTRACTIVENESS["hit_threshold"]
        )
    )
    transport_requests = _transport_requests(matches, teams, threshold)
    if not rounds:
        return {
            "teams": [],
            "hits_by_round": [],
            "hit_threshold": threshold,
            "transport_requests": transport_requests,
        }

    last_round = max(rounds)
    teams_in_schedule = list(schedule.get("teams") or teams.keys())
    appearances: dict[str, dict[int, str]] = {name: {} for name in teams_in_schedule}
    top_counts = defaultdict(int)
    travel = defaultdict(int)
    travel_complete = defaultdict(lambda: True)
    travel_matches = defaultdict(int)
    for match in matches:
        home, away, round_number = match.get("home"), match.get("away"), match.get("round")
        if not isinstance(round_number, int):
            continue
        if home in appearances:
            appearances[home][round_number] = "H"
        if away in appearances:
            appearances[away][round_number] = "A"
        slot_value = _slot_value(match, timeslots_data)
        if slot_value is not None and slot_value >= 3:
            if home in appearances:
                top_counts[home] += 1
            if away in appearances:
                top_counts[away] += 1
        if away in appearances:
            distance = _distance_km(teams.get(away, {}), teams.get(home, {}))
            if distance is None:
                travel_complete[away] = False
            else:
                travel[away] += distance
            travel_matches[away] += 1

    hits = defaultdict(int)
    for match in matches:
        score = match.get("attractiveness")
        if isinstance(score, (int, float)) and score > threshold:
            hits[match["round"]] += 1
    hits_by_round = [
        {"round": round_number, "hits": hits[round_number]}
        for round_number in range(1, last_round + 1)
    ]

    team_reports = []
    for name in teams_in_schedule:
        sequence = [appearances[name].get(round_number, "-") for round_number in range(1, last_round + 1)]
        breaks = sum(
            sequence[index] in {"H", "A"} and sequence[index] == sequence[index - 1]
            for index in range(1, len(sequence))
        )
        team_reports.append({
            "team": name,
            "home_away_pattern": "".join(sequence),
            "breaks": breaks,
            "top_slot_matches": top_counts[name],
            "away_matches": travel_matches[name],
            "travel_km": travel[name] if travel_complete[name] else None,
            "travel_complete": travel_complete[name],
        })

    return {
        "teams": team_reports,
        "hits_by_round": hits_by_round,
        "hit_threshold": threshold,
        "transport_requests": transport_requests,
    }


def explain_match(
    schedule: dict,
    round_number: int,
    home: str,
    away: str,
    *,
    request: dict | None = None,
    teams_data: dict | None = None,
    calendar_data: dict | None = None,
    timeslots_data: dict | None = None,
) -> dict:
    """Describe schedule rules and objectives relevant to a selected fixture."""
    for label, value in (
        ("request", request),
        ("teams_data", teams_data),
        ("calendar_data", calendar_data),
        ("timeslots_data", timeslots_data),
    ):
        if value is not None and not isinstance(value, dict):
            raise ValueError(f"{label} musi być obiektem JSON.")
    match = next(
        (
            item for item in schedule.get("matches", [])
            if item.get("round") == round_number
            and item.get("home") == home
            and item.get("away") == away
        ),
        None,
    )
    if match is None:
        raise ValueError(f"Nie znaleziono meczu {home} – {away} w kolejce {round_number}.")

    reasons = [
        {"rule": "terminarz", "description": f"Mecz gospodarzy {home} z {away} został przypisany do kolejki {round_number}."}
    ]
    if match.get("date"):
        reasons.append({
            "rule": "kalendarz",
            "description": (
                f"Kolejka {round_number} ma datę {match['date']}; terminy wybierano w granicach sezonu, "
                "z pominięciem zablokowanych okresów, okien reprezentacyjnych i unikanych świąt."
                if calendar_data
                else f"Kolejka {round_number} ma datę {match['date']} według kalendarza sezonu."
            ),
        })
    if match.get("day") and match.get("time"):
        reasons.append({
            "rule": "slot",
            "description": f"Przydzielono slot {match['day']} {match['time']}; sloty są unikalne w ramach terminu kolejki.",
        })

    teams = _team_data(teams_data)
    winter_months = set((timeslots_data or {}).get("winter_months", []))
    home_data, away_data = teams.get(home, {}), teams.get(away, {})
    if (
        match.get("date")
        and home_data.get("floodlights") is False
        and match.get("time")
        and home_data.get("evening_from")
        and int(match["date"][5:7]) in winter_months
        and match["time"] < home_data["evening_from"]
    ):
        reasons.append({
            "rule": "oswietlenie",
            "description": f"Gospodarz nie ma oświetlenia, więc wieczorne sloty zimą od {home_data['evening_from']} były wykluczone.",
        })
    if home_data.get("plays_in_europe") is True or away_data.get("plays_in_europe") is True:
        reasons.append({
            "rule": "puchary",
            "description": "Dla drużyny grającej w europejskich pucharach wykluczono piątek i poniedziałek oraz sloty naruszające wymagany odpoczynek, jeśli daty pucharów były dostępne.",
        })
    if teams_data:
        for pair in teams_data.get("derbies", []):
            city = home_data.get("city")
            if set(pair) == {home, away} and city and city == away_data.get("city"):
                reasons.append({
                    "rule": "derby-bezpieczenstwo",
                    "description": "Mecz derbowy w tym samym mieście nie może odbyć się tego samego dnia co inne mecze podwyższonego ryzyka w tym mieście.",
                })
        if match.get("date"):
            for wish in teams_data.get("wishes", []):
                if wish.get("team") not in {home, away}:
                    continue
                if not wish.get("from") or not wish.get("to") or not wish["from"] <= match["date"] <= wish["to"]:
                    continue
                if wish.get("type") == "away_only" and wish["team"] == away:
                    reasons.append({
                        "rule": "zyczenie-away-only",
                        "description": f"Życzenie klubu {away} wymagało meczu wyjazdowego w terminie {wish['from']}–{wish['to']}.",
                    })
                elif wish.get("type") in {"home", "home_on"} and wish["team"] == home:
                    reasons.append({
                        "rule": "zyczenie-home",
                        "description": f"Klub {home} zgłosił życzenie gry u siebie w terminie {wish['from']}–{wish['to']}.",
                    })

        stakes_match = (
            (home_data.get("championship_fight") is True and away_data.get("championship_fight") is True)
            or (home_data.get("relegation_fight") is True and away_data.get("relegation_fight") is True)
        )
        rounds = max((item.get("round", 0) for item in schedule.get("matches", [])), default=0)
        first_leg_rounds = rounds // 2
        configured_stakes_rounds = int(
            (teams_data.get("attractiveness") or {}).get("stakes_rounds", 4)
        )
        first_leg_round = round_number - first_leg_rounds if round_number > first_leg_rounds else round_number
        if stakes_match and first_leg_round > first_leg_rounds - configured_stakes_rounds:
            reasons.append({
                "rule": "mecz-o-stawke",
                "description": "Spotkanie klubów walczących o ten sam cel leży w końcowych kolejkach premiowanych przez cel PRO.",
            })

    if request:
        for pick in request.get("tv_picks", []) + request.get("new_tv_picks", []):
            if (
                pick.get("round") == round_number
                and set(pick.get("teams", [])) == {home, away}
                and (not pick.get("home") or pick["home"] == home)
            ):
                reasons.append({
                    "rule": "wybor-tv",
                    "description": f"Wybór telewizji {pick.get('id', '')} wskazuje ten mecz w kolejce {round_number}.",
                })
        for condition in request.get("home_required", []):
            if condition.get("team") == home and round_number in condition.get("rounds", []):
                reasons.append({
                    "rule": "home_required",
                    "description": f"Nakaz gry u siebie: {home} w kolejce {round_number}.",
                })
        for condition in request.get("home_forbidden", []):
            if condition.get("team") == away and round_number in condition.get("rounds", []):
                reasons.append({
                    "rule": "home_forbidden",
                    "description": f"Zakaz gry u siebie: {away} w kolejce {round_number}; dlatego gra na wyjeździe.",
                })

    if match.get("attractiveness") is not None:
        reasons.append({
            "rule": "atrakcyjnosc",
            "description": f"Atrakcyjność meczu wynosi {match['attractiveness']}/100; wynik wpływa na dobór slotu.",
        })
    if (
        timeslots_data
        and match.get("day")
        and match.get("time")
        and isinstance(match.get("slot_value"), (int, float))
        and match.get("slot_value", 0) >= 3
    ):
        reasons.append({
            "rule": "limity-tv",
            "description": "Slot top tego meczu wlicza się do minimalnych i maksymalnych limitów ekspozycji TV obu drużyn.",
        })
    if timeslots_data and any(
        slot.get("day") == match.get("day")
        and slot.get("time") == match.get("time")
        and slot.get("reserve") is True
        for slot in timeslots_data.get("slots", [])
    ):
        reasons.append({
            "rule": "slot-rezerwowy",
            "description": "Użyto slotu rezerwowego; solver minimalizuje łączną liczbę takich przydziałów.",
        })
    if calendar_data:
        events = schedule.get("calendar", {}).get("local_event_wishes", [])
        if any(
            event.get("team") == home
            and event.get("wish") == "home"
            and event.get("round") == round_number
            for event in events
        ):
            reasons.append({
                "rule": "wydarzenie-lokalne",
                "description": "Lokalne wydarzenie zgłaszało życzenie meczu u siebie w tej kolejce.",
            })
        if any(
            event.get("wish") == "showcase" and event.get("round") == round_number
            for event in events
        ):
            reasons.append({
                "rule": "kolejka-pokazowa",
                "description": "W tej kolejce zaplanowano lokalne wydarzenie pokazowe, a hity wpływają na jej ocenę.",
            })

    return {
        "match": match,
        "reasons": reasons,
        "note": "To wyjaśnienie pokazuje reguły i cele mające zastosowanie, nie dowodzi, że pojedyncza reguła samodzielnie wymusiła ten termin.",
    }


def export_csv(schedule: dict, team: str | None = None) -> str:
    matches = schedule.get("matches", [])
    if team is not None:
        matches = [match for match in matches if team in (match.get("home"), match.get("away"))]
        if not matches:
            raise ValueError(f"Brak meczów drużyny {team!r} w terminarzu.")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=_CSV_FIELDS, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(matches)
    return output.getvalue()


def _ical_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold_ical_line(line: str) -> str:
    folded = []
    current = ""
    byte_count = 0
    for char in line:
        size = len(char.encode("utf-8"))
        if byte_count + size > 75:
            folded.append(current)
            current, byte_count = " ", 1
        current += char
        byte_count += size
    folded.append(current)
    return "\r\n".join(folded)


def export_ical(schedule: dict, team: str) -> str:
    matches = [
        match for match in schedule.get("matches", [])
        if team in (match.get("home"), match.get("away"))
    ]
    if not matches:
        raise ValueError(f"Brak meczów drużyny {team!r} w terminarzu.")

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//PZPN//PRO Scheduler//PL", "CALSCALE:GREGORIAN"]
    for match in sorted(matches, key=lambda item: (item.get("date", ""), item.get("time", ""), item["round"])):
        match_date = match.get("date")
        if not isinstance(match_date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", match_date):
            raise ValueError("Eksport iCal wymaga dat meczów z kalendarza PRO.")
        uid_source = f"{match['round']}\0{match['home']}\0{match['away']}".encode("utf-8")
        uid = hashlib.sha256(uid_source).hexdigest()
        description = _ical_escape(f"Kolejka {match['round']}; {match.get('slot', '')}")
        event = [
            "BEGIN:VEVENT",
            f"UID:{uid}@pzpn-scheduler",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        ]
        game_time = match.get("time")
        if isinstance(game_time, str) and re.fullmatch(r"\d{2}:\d{2}", game_time):
            event.append(f"DTSTART:{match_date.replace('-', '')}T{game_time.replace(':', '')}00")
        else:
            event.append(f"DTSTART;VALUE=DATE:{match_date.replace('-', '')}")
        event.extend([
            f"SUMMARY:{_ical_escape(match['home'])} – {_ical_escape(match['away'])}",
            f"DESCRIPTION:{description}",
            "END:VEVENT",
        ])
        lines.extend(event)
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold_ical_line(line) for line in lines) + "\r\n"
