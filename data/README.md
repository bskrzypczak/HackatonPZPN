# Dane trybu PRO

Cztery pliki JSON z danymi Ekstraklasy 2026/27. Wszystkie są opcjonalne i można je wgrać osobno, w UI albo w CLI.
Plik konkursowy (`--input`) się nie zmienia.

| Plik | Co zawiera |
|---|---|
| `teams.json` | kluby: stadiony, siła, kibice, puchary, derby, życzenia |
| `referees.json` | sędziowie: miasto i rating |
| `calendar.json` | daty sezonu, przerwy, puchary, święta |
| `timeslots.json` | dni i godziny meczów w kolejce |

## `teams.json`

```json
{
  "teams": [
    {
      "name": "Lech Poznań",
      "city": "Poznań",
      "lat": 52.3976, "lon": 16.8587,
      "stadium": "Enea Stadion",
      "capacity": 42837,
      "floodlights": true,
      "evening_from": "15:40",
      "power_rating": 70,
      "plays_in_europe": true,
      "europe_competition": "Liga Europy (faza ligowa)",
      "championship_fight": true,
      "relegation_fight": false,
      "attendance": {"2016/17": 19631, "...": 0, "2025/26": 31066},
      "attendance_2026_27_so_far": 28234,
      "stadium_fill": 0.687,
      "stadium_fill_seasons": 3,
      "tv_viewers": 333000,
      "timezone": "Europe/Warsaw",
      "city_population_mln": 0.54
    }
  ],
  "derbies": [["Wisła Kraków", "Cracovia"]],
  "shared_stadiums": [["Wisła Kraków", "Wieczysta Kraków"]],
  "wishes": [
    {"team": "Lech Poznań", "type": "away_only", "from": "2027-03-08", "to": "2027-03-14",
     "reason": "wymiana murawy na Enea Stadionie"}
  ],
  "attractiveness": {
    "weights": {
      "power_rating": 30, "attendance": 20, "tv_viewers": 20,
      "stadium_fill": 15, "attendance_trend": 15
    },
    "derby_bonus": 10,
    "stakes_bonus": 10,
    "hit_threshold": 70,
    "hit_balance_weight": 1,
    "calm_rounds": 2,
    "calm_max_hits": 0,
    "stakes_rounds": 4,
    "wish_weight": 5,
    "showcase_weight": 5,
    "break_slack": 1
  }
}
```

| Pole | Znaczenie |
|---|---|
| `name`, `city`, `lat`, `lon` | nazwa klubu, miasto, współrzędne stadionu (do odległości i mapy) |
| `stadium`, `capacity` | stadion i jego pojemność |
| `floodlights` | czy stadion ma oświetlenie |
| `evening_from` | od tej godziny w miesiącach zimowych potrzebne jest oświetlenie (zachód słońca w grudniu, inny w Szczecinie, inny w Białymstoku) |
| `power_rating` | siła drużyny 0–100 |
| `plays_in_europe`, `europe_competition` | czy i w jakich pucharach gra (wtedy pilnujemy odpoczynku i terminów z `calendar.json`) |
| `championship_fight`, `relegation_fight` | czy walczy o mistrzostwo / o utrzymanie (takie mecze przesuwamy na koniec sezonu) |
| `attendance` | średnia frekwencja w ostatnich 10 sezonach, `null` = klub nie grał wtedy w Ekstraklasie (trend: rośnie czy traci kibiców) |
| `attendance_2026_27_so_far` | średnia frekwencja w bieżącym sezonie |
| `stadium_fill`, `stadium_fill_seasons` | średnie zapełnienie stadionu (0–1) i z ilu sezonów je policzono |
| `tv_viewers` | szacowana liczba widzów przed telewizorem na mecz z udziałem klubu |
| `timezone` | strefa czasowa klubu |
| `city_population_mln` | liczba mieszkańców miasta w mln |
| `derbies` | pary derbowe i klasyki (mecze podwyższonego ryzyka i większej atrakcyjności) |
| `shared_stadiums` | drużyny na jednym stadionie: nigdy obie u siebie w tej samej kolejce |
| `wishes` | życzenia klubów w zakresie dat: `away_only` (twardy zakaz gospodarza), `home`/`home_on` (miękkie życzenie gospodarza), `from`, `to`, `reason`; wymagają `calendar.json` |
| `attractiveness.weights` | względne wagi (nieujemne) składników bazowej oceny; co najmniej jedna musi być dodatnia |
| `attractiveness.derby_bonus`, `stakes_bonus` | punkty dodawane za derby oraz parę klubów walczących o ten sam cel |
| `attractiveness.hit_threshold` | wynik **powyżej** progu oznacza hit |
| `attractiveness.hit_balance_weight` | kara za odchylenie liczby hitów w kolejce od średniej |
| `attractiveness.calm_rounds`, `calm_max_hits` | limit hitów w pierwszych kolejkach; kolejka pokazowa jest z niego wyłączona. Domyślne 2 kolejki dotyczą pełnej ligi 18-zespołowej; w mniejszych ligach stare dane bez `calm_rounds` zachowują dotychczasowe zachowanie. Runda rewanżowa powtarza spokojne pary w kolejkach 18 i 19. |
| `attractiveness.stakes_rounds` | liczba końcowych kolejek (3–5) dla miękkiego celu meczów o stawkę |
| `attractiveness.wish_weight`, `showcase_weight` | wagi miękkich życzeń gospodarza i lokalnych kolejek pokazowych |
| `attractiveness.break_slack` | maksymalna liczba dodatkowych przerw względem najlepszego wyniku z pierwszego kroku (0–2) |

Wynik meczu jest ważoną średnią cech 0–100, znormalizowaną względem klubów w pliku; brakująca cecha ma
neutralny wynik 50. Frekwencja i zapełnienie dotyczą gospodarza, widzowie TV i trend są uśredniane dla
obu klubów. Trend to nachylenie regresji liniowej z dostępnych, niepustych sezonów (null jest pomijany).
Premie są dodawane na końcu, a wynik ograniczany do 0–100. Składniki wag mogą mieć dowolną wspólną skalę.

## `referees.json`

```json
{
  "referee_rest_window": 4,
  "referee_max_in_window": 3,
  "referees": [
    {"id": "R01", "name": "Adam Wierzbicki", "city": "Płock", "lat": 52.546, "lon": 19.706,
     "rating": 96, "max_matches": 20, "unavailable": ["2026-10-11"]}
  ]
}
```

| Pole | Znaczenie |
|---|---|
| `id`, `name` | identyfikator i imię i nazwisko (sędziowie fikcyjni) |
| `city`, `lat`, `lon` | miasto sędziego: nie sędziuje drużyn ze swojego miasta, a odległość liczymy do stadionu |
| `rating` | ocena 0–100: najlepsi dostają najważniejsze mecze |
| `max_matches` | opcjonalny twardy limit meczów sędziego w sezonie; domyślnie `ceil(1.3 × liczba_meczów / liczba_sędziów)` |
| `unavailable` | dni, w których sędzia jest niedostępny |
| `referee_rest_window`, `referee_max_in_window` | maksymalna liczba meczów sędziego w każdym oknie kolejnych kolejek; domyślnie 3 mecze na 4 kolejki |

W przykładowym zestawie sześciu najwyżej ocenionych sędziów ma limit 16, a pozostali limit 15
(razem 306 miejsc na 306 meczów), aby wymusić równomierną obsadę; po pominięciu `max_matches`
obowiązuje wyliczony domyślny limit 20.

## `calendar.json`

```json
{
  "season": {"name": "2026/27", "start": "2026-07-24", "end": "2027-05-23", "rounds": 34},
  "midweek_allowed": false,
  "blocked": [{"from": "2026-12-15", "to": "2027-01-28", "reason": "przerwa zimowa"}],
  "national_team_windows": [{"from": "2026-09-21", "to": "2026-10-06", "matches": 4, "name": "okno FIFA"}],
  "european_dates": [{"competition": "UEL", "stage": "MD1", "dates": ["2026-09-16", "2026-09-17"]}],
  "public_holidays": [{"date": "2026-11-01", "name": "Wszystkich Świętych", "avoid": true}],
  "local_events": [
    {"date": "2026-12-04", "team": "Górnik Zabrze", "wish": "home", "name": "Barbórka"},
    {"date": "2027-04-03", "wish": "showcase", "name": "100 lat ligowej piłki w Polsce"},
    {"date": "2027-05-15", "city": "Warszawa", "type": "concert", "wish": "no_home",
     "name": "Koncert stadionowy (przykład)"}
  ]
}
```

| Pole | Znaczenie |
|---|---|
| `season` | początek i koniec sezonu, liczba kolejek |
| `midweek_allowed` | czy wolno grać kolejki w środku tygodnia |
| `blocked` | okresy bez meczów (przerwa zimowa) |
| `national_team_windows` | przerwy na mecze reprezentacji |
| `european_dates` | dni meczów pucharowych: `UCL` (Liga Mistrzów), `UEL` (Liga Europy), `UECL` (Liga Konferencji), z etapem rozgrywek |
| `public_holidays` | święta; `avoid: true` = lepiej wtedy nie grać |
| `local_events` | lokalne okazje: `wish: "home"` – drużyna chce grać u siebie, `wish: "showcase"` – kolejka z hitami, `wish: "no_home"` – nie grać u siebie w tym mieście i dniu (wymaga `city`) |
| `foreign_matches` | statyczne mecze zagraniczne: rozgrywki, gospodarze, goście, data, godzina polska i `confirmed`; nakładające się hity są miękko karane, a nieuniknione kolizje raportowane |

Wpisy koncertowe w przykładowym `calendar.json` są fikcyjnymi zdarzeniami testowymi, a nie prawdziwymi
koncertami ani nazwami artystów. Jeśli przez wydarzenie `no_home` wszystkie inne sloty odpadają,
solver zachowuje dostępny slot i dodaje ostrzeżenie. `foreign_matches` to statyczne pozycje demonstracyjne;
godziny są podane w czasie polskim, a `confirmed: false` oznacza godzinę szacunkową.

## `timeslots.json`

```json
{
  "slots": [
    {"day": "fri", "time": "18:00", "value": 1},
    {"day": "sat", "time": "17:30", "value": 3},
    {"day": "sat", "time": "12:15", "value": 1, "reserve": true}
  ],
  "winter_months": [11, 12, 1, 2, 3]
}
```

| Pole | Znaczenie |
|---|---|
| `day`, `time` | dzień (`tue`, `wed`, `fri`, `sat`, `sun`, `mon`) i godzina rozpoczęcia |
| `value` | atrakcyjność terminu: 1 niska, 2 średnia, 3 top (najlepsze mecze trafiają do najlepszych terminów) |
| `reserve` | slot rezerwowy, używany tylko gdy inaczej się nie da |
| `winter_months` | miesiące, w których obowiązuje reguła oświetlenia (`evening_from` w `teams.json`) |
| `tv_top_min_per_team`, `tv_top_max_per_team` | minimalna i maksymalna liczba meczów drużyny w slotach top (`value: 3`); domyślnie 15 i 23 |

Sloty mogą też używać dni `tue` i `wed` dla kolejek środowych/wtorkowych. Jeśli nie podano `timeslots.json`,
tryb PRO korzysta z domyślnego zestawu Ekstraklasy (w tym limitów TV 15–23).

## Walidacja plików

Pliki są opcjonalne i nie wymagają pola `schema_version`. Z katalogu `_backend` można zwalidować dowolny
podzbiór przed uruchomieniem solvera:

```bash
python solve.py --validate-data --teams ../data/teams.json --referees ../data/referees.json \
  --calendar ../data/calendar.json --timeslots ../data/timeslots.json
```

Kod wyjścia `0` oznacza poprawne pliki, a `2` błędy wskazane po polsku na stderr. Te flagi można też
dodać do zwykłego polecenia z `--input` i `--output`; pliki zostaną sprawdzone przed solverem. W trybie
`--pro` pliki `teams.json`, `calendar.json` i `timeslots.json` wpływają na cele, daty i przydział godzin.
`referees.json` jest walidowany, ale nie jest jeszcze używany do przydziału sędziów.

Panel operatora może korzystać z `POST /validate-data`, wysyłając wybrane dokumenty jako tekst JSON:

```json
{
  "files": {
    "teams": "{\"teams\":[{\"name\":\"Lech\",\"city\":\"Poznań\",\"lat\":52.4,\"lon\":16.9,\"stadium\":\"Enea Stadion\",\"capacity\":42837,\"floodlights\":true}]}",
    "timeslots": "{\"slots\":[{\"day\":\"sat\",\"time\":\"17:30\",\"value\":3}]}"
  }
}
```

Odpowiedź zawiera `status` (`VALID` albo `INVALID_INPUT`), listę poprawnie sprawdzonych typów w `validated`
i błędy po polsku w obiekcie `errors`, pogrupowane według typu pliku. W trybie PRO `referees.json` służy
do przydziału sędziów po przydziale godzin: wymaga `teams.json`, a daty `unavailable` wymagają dat meczów
(zwykle dostarczanych przez `calendar.json`). Bez pliku sędziów solver pozostawia mecze bez obsady.