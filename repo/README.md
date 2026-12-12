# PZPN 2026 – generator terminarza ligi (Challenge 1)

Program układa terminarz ligi piłkarskiej (8–25 drużyn, 1 lub 2 rundy, pauzy przy nieparzystej liczbie
drużyn) zgodnie z regułami z karty zadania albo **dowodzi, że terminarza nie ma** (`INFEASIBLE_PROVEN`
wraz z nieredukowalnym zbiorem sprzecznych warunków). Obsługuje też zmianę w trakcie sezonu (K23).

Zespół: False9. Licencja: MIT. Rozwiązanie korzysta z OR-Tools CP-SAT (Apache 2.0).

## Szybki start

```bash
pip install -r requirements.txt
python solve.py --input dane.json --output wynik.json
```

Opcje: `--time-limit SEKUNDY` (budżet całego procesu; domyślnie zależy od danych) i `--verbose`
(postęp na stderr). Jedno polecenie, dwa parametry, bez dostępu do sieci.

### Docker (tak jak ocenia jury)

```bash
docker build -t pzpn-scheduler .
docker run --rm -v "$PWD/io:/io" pzpn-scheduler --input /io/dane.json --output /io/wynik.json
```

Kontener działa jako UID 10000 z systemem plików tylko do odczytu: wynik zapisujemy atomowo
(plik tymczasowy w katalogu wyniku, potem zmiana nazwy), nic innego nie jest zapisywane.

## Aplikacja dla operatora (K31)

```bash
python app.py        # http://localhost:8000
```

Bez dodatkowych zależności, ten sam solver co `solve.py`. Scenariusz pokazu: wybierz ligę (8, 9 lub 16 drużyn),
dodaj wybór telewizji (kolejka, dwie drużyny, opcjonalnie gospodarz) i kliknij „Dodaj i przelicz”;
widok **Terminarz** pokazuje mecze kolejka po kolejce, a **Macierz dom–wyjazd** pokazuje D/W/pauzę dla każdej drużyny
w każdej kolejce z zaznaczonymi przerwami. Gdy warunki się wykluczają, panel wypisuje je po polsku
(np. „Wybór telewizji: Legia – Wisla w kolejce 1”) i informuje, że usunięcie dowolnego z nich usuwa sprzeczność.
**Eksport CSV** zapisuje terminarz (kolejka; gospodarz; gość). Inne warunki (zakazy, nakazy, grupy) wkleja się w polu JSON.

## Jak to działa

```
solve.py                 punkt wejścia (uruchamia zegar procesu przed importem ortools)
scheduler/
  instance.py            dane wejściowe -> Inst
  model.py               zmienne CP-SAT i reguły strukturalne (H2, H3, pauzy, przerwy)
  rules.py               reguły ligi: jedna funkcja = jeden warunek  <- tu dodajemy nowe reguły
  search.py              ustawienia solvera, zapis najlepszego terminarza na bieżąco
  explain.py             rdzeń sprzeczności i redukcja do zbioru nieredukowalnego (K19/K20)
  lns.py                 przeszukiwanie lokalne dla K23 (jak najmniej zmienionych meczów)
  cli.py                 budżet czasu, kolejność prób, statusy
```

Najważniejsze decyzje:

* **Model jednej rundy.** Przy `legs=2` modelujemy tylko pierwszą rundę, druga jest jej lustrem
  (gospodarz i gość zamienieni). To połowa zmiennych, a lustro jest zawsze spełnione.
* **Pauza to brak H i A.** Drużyna pauzująca nie ma ani meczu u siebie, ani na wyjeździe, więc pauza
  przerywa serię i nie jest przerwą. Nie ma fikcyjnej drużyny.
* **Wynik na bieżąco.** Każdy lepszy terminarz jest zapisywany od razu. Po upływie limitu liczy się plik,
  który już istnieje, więc przy K3, K5, L5 i K23 zawsze mamy najlepszy dotychczasowy wynik.
* **Uczciwy status.** `INFEASIBLE_PROVEN` tylko wtedy, gdy solver udowodnił brak rozwiązania; w przeciwnym
  razie `UNKNOWN` (fałszywa sprzeczność jest karana). Gdy warunki miękkie (K6, K7, K8) są niemożliwe do
  spełnienia, program wraca do samych reguł twardych, żeby nie stracić terminarza.
* **Sprzeczności.** Każdy warunek z identyfikatorem dostaje literał założenia. Solver zwraca rdzeń
  niewykonalności, a potem „filtr usuwający” sprawdza, czy po wyrzuceniu któregokolwiek warunku terminarz
  istnieje (nieredukowalność, K20).
* **K23.** Rozwiązanie startowe to stary terminarz (hint), potem LNS: najpierw naprawa starego terminarza
  tylko wokół drużyn dotkniętych nowymi warunkami, potem losowe poprawki sąsiedztwa.
* **Budżet czasu** (cały proces razem z importem): 7 s dla 8 drużyn, 17 s dla K3/K4/K23 i lig nieparzystych
  lub większych niż 16, 50 s dla pozostałych testów ligi 16 drużyn.

## Jak dodać regułę

1. W `scheduler/instance.py` dodaj pole (np. `max_away_in_first_half`) i wczytaj je w `parse`.
2. W `scheduler/rules.py` napisz funkcję i oznacz ją `@hard_rule` (zawsze obowiązuje) albo `@soft_rule`
   (warunek punktowany, próbowany jako twardy, a przy braku rozwiązania odrzucany):

   ```python
   @hard_rule
   def my_rule(mo):
       for item in mo.inst.my_items:
           for rr in range(mo.inst.R):
               mo.add(mo.full_home(mo.idx[item["team"]], rr) <= 1, item["id"])  # id trafi do raportu sprzeczności
   ```

   Pomocnicze: `mo.full_home(i, rr)`, `mo.full_away(i, rr)` (literały z uwzględnieniem lustra),
   `mo.meet_lit(i, j, rr)` (czy drużyny grają ze sobą), `mo.brk[i, rr]` (przerwa), `mo.add`, `mo.add_clause`.
3. W `tests/test_rules.py` dodaj test „reguła działa” i w `tests/test_contradictions.py` przypadek sprzeczności.
4. `python -m pytest` – wszystko musi przejść.

## Jak zdiagnozować błąd

* `python solve.py --input x.json --output y.json --verbose` pokazuje kolejne rozwiązania, status solvera
  i przebieg LNS (czasy od startu procesu).
* `python -m validator --input x.json --output y.json --json` (walidator jury) wskazuje złamany warunek,
  np. `H5 [B1]: Legia and Polonia both at home in round 4`.
* `INFEASIBLE_PROVEN` z polem `conflict` pokazuje identyfikatory warunków, które się wykluczają.
* `UNKNOWN` oznacza, że w budżecie czasu nie znaleziono terminarza ani dowodu; sprawdź `--verbose` i spróbuj
  większego `--time-limit`.

## Testy

```bash
pip install -r requirements-dev.txt
python -m pytest                 # szybkie: reguły, przypadki brzegowe, sprzeczności, testy własności (kilka sekund)
python -m pytest -m slow         # testy jawne jury i pilnowanie wydajności (kilka minut)
python run_public_tests.py       # tabela wyników na testach jawnych (walidator jury)
PROP_SEED_OFFSET=100 python -m pytest tests/test_properties.py   # inna próbka testów własności
```

| Plik | Co sprawdza |
| --- | --- |
| `tests/test_rules.py` | każda reguła osobno + lustro, pauzy, wybór telewizji, grupy, serie |
| `tests/test_edge_cases.py` | błędne dane, 2 i 4 drużyny, niekompletny wynik przy małym budżecie |
| `tests/test_contradictions.py` | zbiór sprzeczności jest dokładny i **nieredukowalny** |
| `tests/test_properties.py` | losowe instancje wykonalne z konstrukcji (ziarno = numer testu) |
| `tests/test_regression_detection.py` | usunięcie reguły bezpieczeństwa jest wykrywane przez testy |
| `tests/test_public_and_performance.py` | testy jawne jury, limity czasu, wynik lepszy od odniesienia jury |

Przykład błędu, który testy wykrywają: po usunięciu `security_pairs` z `HARD_RULES` ten sam test zwraca
terminarz łamiący H5 (`test_removing_security_rule_is_detected`).

## Znane ograniczenia

* Raport sprzeczności jest nieredukowalny, jeśli starczy czasu na filtr usuwający; przy bardzo dużych ligach
  może zostać rdzeń, który nie jest jeszcze minimalny.
* Warunki bez testów na tym hackathonie (K9–K12, K21, K22, K24–K30, L3, L6) nie są zaimplementowane.
* Przy L5 (liga 16 drużyn, jak najmniej przerw) wynik jest bliski, ale nie zawsze równy celowi jury.
