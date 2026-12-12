# Kontrakt API frontend ↔ backend

Frontend rozmawia z backendem przez JSON po HTTP. Dopóki backendu nie ma, działa wbudowany mock
(`src/api/mock-backend.js`) z dokładnie tym samym interfejsem. Żeby przełączyć się na backend, ustaw
`VITE_API_URL` w pliku `.env` (zob. `.env.example`). Wszystkie wywołania są w `src/api/http-backend.js`.

Generowanie trwa od kilku do kilkudziesięciu sekund (limit solvera), więc nie jest jednym długim
żądaniem: frontend zakłada zadanie, a potem co sekundę pyta o jego stan (etap, postęp, najlepszy dotąd
wynik). Dzięki temu działa ekran ładowania i przycisk „Anuluj”.

## Przegląd

| Metoda | Ścieżka | Do czego |
| --- | --- | --- |
| GET | `/api/competitions` | lista rozgrywek z domyślną listą drużyn (gdy użytkownik nie wgra `teams.json`) |
| POST | `/api/validate` | sprawdzenie wgranych plików, błędy po polsku |
| POST | `/api/jobs` | start generowania (także „Generuj ponownie” i „Generuj od kolejki X”) |
| GET | `/api/jobs/{id}` | stan zadania; po zakończeniu zawiera wynik |
| DELETE | `/api/jobs/{id}` | anulowanie |
| GET | `/api/plans` | zapisane plany (kafelki na stronie głównej) |
| GET | `/api/plans/{id}` | jeden plan z wynikiem |
| POST | `/api/plans` | zapis planu pod nazwą |
| DELETE | `/api/plans/{id}` | usunięcie planu |

Eksport (JSON, CSV, iCal, PDF przez wydruk) robi przeglądarka z wyniku, backend nic nie musi.

## Błędy

Każda odpowiedź z kodem ≥ 400 ma ciało:

```json
{ "message": "Dane wejściowe mają błędy.", "errors": [{ "file": "teams.json", "path": "teams[3].name", "message": "Brak nazwy drużyny." }] }
```

`errors` jest opcjonalne; `file` i `path` też. Komunikaty po polsku – frontend pokazuje je wprost.

## GET /api/competitions

```json
[
  { "id": "ekstraklasa", "name": "PKO BP Ekstraklasa", "season": "2026/27", "teams": 18, "legs": 2,
    "default_teams": ["Cracovia", "GKS Katowice", "..."] }
]
```

## POST /api/validate

Ciało: dowolny podzbiór plików (te same formaty co w `data/README.md`).

```json
{ "teams": { "teams": [...] }, "referees": { "referees": [...] }, "calendar": { ... }, "timeslots": { ... } }
```

Odpowiedź `200`: `{ "ok": true, "errors": [] }` albo `{ "ok": false, "errors": [{ "file": "referees.json", "message": "..." }] }`.
Odpowiada temu `python solve.py --validate-data ...` w CLI.

## POST /api/jobs

```json
{
  "mode": "pro",
  "competition": "ekstraklasa",
  "input": { "teams": ["Cracovia", "GKS Katowice", "..."], "legs": 2, "scored": [] },
  "teams": { "teams": [...], "derbies": [...], "shared_stadiums": [...], "wishes": [...] },
  "referees": { "referees": [...] },
  "calendar": { "season": {...}, "blocked": [...], "national_team_windows": [...], "european_dates": [...], "public_holidays": [...], "local_events": [...] },
  "timeslots": { "slots": [{ "day": "fri", "time": "18:00", "value": 1 }, ...], "winter_months": [11, 12, 1, 2, 3] },
  "options": {}
}
```

- `mode`: `"basic"` (tylko wymagania konkursowe) albo `"pro"`. W BASIC pola `teams`, `referees`,
  `calendar`, `timeslots` są `null`.
- `input`: plik konkursowy w formacie solvera (`--input`). Frontend wypełnia `teams` i `legs`; backend może
  dołożyć inne pola (np. `tv_picks`), gdy UI zacznie je zbierać.
- `teams`, `referees`: pliki wgrane przez użytkownika albo `null`.
- `calendar`: wgrany albo domyślny `calendar.json`, do którego frontend dopisuje w `blocked` dni zablokowane
  ręcznie (`{ "from": "2026-10-10", "to": "2026-10-10", "reason": "zablokowane ręcznie" }`).
- `timeslots`: zawsze budowane z edytora tygodnia (także po wgraniu pliku – plik tylko wypełnia edytor).
- `options` dla przeliczania:
  - „Generuj ponownie”: `{}`.
  - „Generuj od kolejki X”: `{ "from_round": 19, "previous_schedule": [ ...matches z poprzedniego wyniku... ] }` –
    kolejki przed X zostają bez zmian, dalsze można zmienić jak najmniej (tryb in-season / K23).

Odpowiedź `202`: `{ "job_id": "job-abc123" }`. Błąd walidacji: `400` z `errors`.

## GET /api/jobs/{id}

W trakcie:

```json
{ "job_id": "job-abc123", "status": "running", "stage": "pairs", "progress": 0.42, "best": { "breaks": 38 } }
```

- `status`: `queued` | `running` | `done` | `failed` | `cancelled`.
- `stage`: `calendar` | `pairs` | `slots` | `referees` (pasek etapów na ekranie ładowania).
- `progress`: 0–1 (może być szacunkiem z czasu i budżetu solvera).
- `best`: najlepszy dotąd wynik, opcjonalny (`breaks`, przy K23 `changed_matches`).

Po zakończeniu:

```json
{
  "job_id": "job-abc123",
  "status": "done",
  "progress": 1,
  "result": {
    "status": "FEASIBLE",
    "mode": "pro",
    "matches": [
      { "round": 1, "home": "Lech Poznań", "away": "Cracovia", "date": "2026-07-25", "time": "20:15",
        "slot_value": 3, "attractiveness": 74, "referee": { "id": "R01", "name": "Adam Wierzbicki", "city": "Płock" } }
    ],
    "calendar": { "round_dates": { "1": "2026-07-24" } },
    "summary": { "teams": 18, "rounds": 34, "matches": 306, "breaks": 34, "changed_matches": null },
    "warnings": ["..."]
  }
}
```

`result` to wynik solvera w trybie PRO (nadzbiór formatu konkursowego: `round`, `home`, `away` zawsze są).
Pola `date`, `time`, `slot_value` (0 = rezerwowy, 1–3), `attractiveness`, `referee` są opcjonalne – w BASIC
ich nie ma i UI pokazuje same pary. `summary` i `warnings` też są opcjonalne.

Porażka: `{ "status": "failed", "error": { "message": "...", "errors": [...] } }`. Jeśli solver udowodnił
sprzeczność (`INFEASIBLE_PROVEN`), w `error.errors` warto podać sprzeczne warunki z identyfikatorami.

## Plany

`POST /api/plans` – ciało `{ "name": "Ekstraklasa 2026/27, wersja 1", "competition": "ekstraklasa", "payload": {...}, "result": {...} }`,
odpowiedź: plan bez `payload` i `result` (`{ "id", "name", "competition", "created_at", "summary", "season" }`).

`GET /api/plans` – lista takich skrótów. `GET /api/plans/{id}` – pełny plan z `payload` i `result`.
Mock trzyma plany w `localStorage` przeglądarki.
