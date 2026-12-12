# PZPN 2026 – generator terminarza ligi (Challenge 1)

Program układa terminarz ligi piłkarskiej (8–25 drużyn, 1 lub 2 rundy, pauzy przy nieparzystej liczbie
drużyn) zgodnie z regułami z karty zadania albo **dowodzi, że terminarza nie ma** (`INFEASIBLE_PROVEN`
wraz z nieredukowalnym zbiorem sprzecznych warunków). Obsługuje też zmianę w trakcie sezonu (K23).

Tryb `BASIC` jest domyślny i zachowuje dokładnie format oraz wynikowe zachowanie solvera konkursowego.
Tryb `PRO` wymusza pełny sezon z dwiema rundami i lustrem (`legs=2`) oraz jest dostępny przez `--pro`
i przełącznik w panelu operatora. Flaga `--basic` utrzymuje tryb konkursowy; obraz Dockera uruchamia ją
automatycznie przez `ENTRYPOINT`.

Zespół: False9. Licencja: MIT. Rozwiązanie korzysta z OR-Tools CP-SAT (Apache 2.0).

## Szybki start

```bash
pip install -r requirements.txt
python solve.py --input dane.json --output wynik.json
```

Opcje: `--time-limit SEKUNDY` (budżet całego procesu; domyślnie zależy od danych) i `--verbose`
(postęp na stderr). Jedno polecenie, dwa parametry, bez dostępu do sieci.

### Etap 1 – kalendarz PRO

Tryb PRO może przyjąć `calendar.json` przez `--calendar`:

```bash
python solve.py --pro --input dane.json --output wynik.json --calendar ../data/calendar.json
```

Backend przypisuje kolejki kolejno do dostępnych weekendów. Jeśli weekendów brakuje, a
`midweek_allowed` jest ustawione na `true`, używa wtorków i środ. Zakazane okresy, okna
reprezentacyjne i święta z `avoid: true` są pomijane. Gdy liczba terminów jest niewystarczająca,
wynik ma status `INVALID_INPUT` i czytelną informację o liczbie brakujących kolejek.

Wynik PRO dodaje do każdego mecza pole `date` oraz obiekt `calendar` z:

- `round_dates` – przypisanie numerów kolejek do dat,
- `local_event_wishes` – życzenia lokalne przypisane do najbliższej kolejki,
- `european_dates` – terminy pucharów europejskich dla następnego etapu.

Tryb BASIC nie wczytuje kalendarza i zachowuje dotychczasowy format wyniku.

### Etap 2 – atrakcyjność i cele PRO

W trybie PRO plik `teams.json` włącza ocenę atrakcyjności każdego meczu (0–100), dołączaną do meczu
w polu `attractiveness`. Ocena uwzględnia siłę obu klubów, frekwencję gospodarza, widzów TV obu klubów,
zapełnienie stadionu gospodarza, trend frekwencji z dostępnych sezonów oraz premię za derby i mecze
dwóch klubów walczących o mistrzostwo lub utrzymanie.

Optymalizacja PRO przebiega po twardych regułach: najpierw solver minimalizuje przerwy, a następnie
optymalizuje rozłożenie hitów, końcówkę sezonu dla meczów o stawkę i życzenia gospodarzy. Drugi krok
może dopuścić niewielki wzrost liczby przerw (`break_slack`, domyślnie 1). Współdzielone stadiony
z `teams.json` pozostają regułą twardą. Życzenia `away_only` są mapowane na kolejki wyłącznie wtedy,
gdy podano poprawny `calendar.json`; bez kalendarza wynik zawiera ostrzeżenie.

Przykład:

```bash
python solve.py --pro --input dane.json --output wynik.json \
  --teams ../data/teams.json --calendar ../data/calendar.json
```

Wagi i parametry atrakcyjności ustawia się opcjonalnym obiektem `attractiveness` w `teams.json`.
Szczegóły oraz wartości domyślne są opisane w [`data/README.md`](../data/README.md).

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

### API dla planera React

`app.py` udostępnia także API opisane w [`../_frontend/API.md`](../_frontend/API.md): rozgrywki, walidację
plików PRO, asynchroniczne zadania `/api/jobs` oraz trwałe plany `/api/plans`. Zadania uruchamiają
istniejący `solve.py` jako proces potomny; BASIC przekazuje tryb `--basic`, a anulowanie zatrzymuje ten
proces. Plany są zapisywane domyślnie w `~/.pzpn/plans`; zmień lokalizację zmienną `PZPN_PLANS_DIR`.

Aby uruchomić frontend developerski, w drugim terminalu użyj `cd ../_frontend`, ustaw
`VITE_API_URL=http://localhost:8000` w `.env` i uruchom `npm run dev`. Bez adresu API frontend działa
na mocku; przy skonfigurowanym adresie błędy połączenia z backendem są pokazywane w kreatorze.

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
  patterns.py            skrót dla przerw: wzory dom/wyjazd z minimum n-2 przerw, pary dobierane swobodnie
  canonical.py           szablon metody kołowej (z niego biorą się wzory dla patterns.py)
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
* **Najpierw wzory, potem pary (przerwy).** W jednej rundzie ligi parzystej minimum to n−2 przerw
  (bez przerwy mogą być tylko dwie drużyny: DWDW… i WDWD…). Szablon metody kołowej osiąga to minimum, a liczba
  przerw zależy tylko od jego zestawu wzorów dom/wyjazd. Bierzemy więc te wzory (8 różnych zestawów dla
  przesunięć, odwrócenia i zamiany dom/wyjazd), CP-SAT przypisuje drużyny do wzorów i swobodnie dobiera pary,
  ze wszystkimi regułami twardymi. Gdy się uda, mamy dowodliwie najlepszy wynik w około sekundę. Gdy telewizja
  wymusza na którejś drużynie dwie przerwy, każdy zestaw odpada w setnych sekundy.
* **„Bliźniaki” (drugi krok).** Jak w szablonie, drużyny łączymy w pary o zawsze przeciwnym statusie
  dom/wyjazd, a każda drużyna ma najwyżej 2 przerwy. To ograniczenie tylko zawęża poszukiwania (nigdy nie daje
  błędnego terminarza i nie służy do dowodu sprzeczności), a terminarze bliskie minimum znajduje w kilka sekund
  (np. jawny L5_02: 16 przerw = cel jury). Potem zwykły model może już tylko poprawić zapisany wynik.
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
* Przy L5 (liga 16 drużyn, jak najmniej przerw) minimum n−2 osiągamy zawsze, gdy da się je pogodzić z warunkami.
  Gdy mecze TV wymuszają więcej przerw, wynik daje krok „bliźniaków” (wszystkie testy jawne i z puli API
  osiągają cel jury), ale nie ma dowodu, że tak będzie na każdym teście ukrytym.

## Tryb PRO – plan rozwoju (zadania)

Wszystkie zespoły mają komplet punktów z testów, więc o wyniku zdecyduje wartość biznesowa. Tryb BASIC to
obecny solver (dokładnie to, czego wymaga konkurs). Tryb PRO dokłada kalendarz, godziny, sędziów i ocenę
atrakcyjności meczów.

### Zasady architektury

* **BASIC jest nietykalny.** Jury uruchamia obraz Dockera bez flag, więc `Dockerfile` przekazuje `--basic`
  (albo: PRO bez pól PRO w danych zachowuje się identycznie jak BASIC). Test regresji: wynik BASIC bit w bit
  taki sam jak przed zmianami na wszystkich testach jawnych.
* **PRO = kolejne etapy po BASIC**, każdy z osobnym, małym modelem:
  1. *Kalendarz*: kolejki -> daty (weekendy, przerwy, puchary).
  2. *Pary i gospodarze*: obecny solver + nowe cele miękkie (hity, mecze o stawkę, życzenia klubów).
  3. *Godziny*: mecze kolejki -> sloty (dzień, godzina) według atrakcyjności.
  4. *Sędziowie*: przydział do meczów.
  5. *Raporty*: sprawiedliwość, ekspozycja w TV, kilometry, eksport.
* **Format wyniku PRO jest nadzbiorem BASIC**: każdy mecz ma dalej `round`, `home`, `away`, a dochodzą
  `date`, `time`, `slot`, `referee`, `attractiveness`.
* **Dane przykładowe są oznaczone jako szacunkowe.** Frekwencje i oglądalność w demo nie udają oficjalnych
  danych, chyba że podamy źródło.

### Zadania

Priorytet: **P1** – rdzeń prezentacji, **P2** – mocne uzupełnienie, **P3** – jeśli starczy czasu.

**Etap 0. Szkielet trybu PRO i dane**
- [x] T0.1 (P1) Flaga `--basic` w CLI, `ENTRYPOINT` w Dockerfile z `--basic`, przełącznik BASIC/PRO w UI.
- [x] T0.2 (P1) Test regresji: BASIC daje te same wyniki co dziś na 45 testach jawnych.
- [x] T0.3 (P1) Format danych: osobne pliki JSON opisane w [`data/README.md`](../data/README.md), bez
      `schema_version`; walidacja z czytelnymi błędami po polsku i opcje CLI `--teams`, `--referees`,
      `--calendar`, `--timeslots` są zaimplementowane; UI należy do osobnego zakresu w `frontend/`.
- [x] T0.4 (P1) Dane Ekstraklasy – drużyny (`teams.json`): 18 klubów, miasta ze współrzędnymi, stadion,
      pojemność, frekwencje z ostatnich 10 sezonów, oglądalność TV, puchary europejskie, oświetlenie.
      Każda liczba ze źródłem (pole `source`) albo oznaczona jako szacunek.
- [x] T0.5 (P1) Dane – sędziowie (`referees.json`): lista sędziów Ekstraklasy (identyfikator, miasto, rating).
- [x] T0.6 (P1) Dane – kalendarz (`calendar.json`): sezon, przerwa zimowa, okna FIFA, tygodnie pucharów
      europejskich, święta państwowe, święta lokalne.
- [x] T0.7 (P1) Dane – sloty (`timeslots.json`): układ godzin Ekstraklasy (dni, godziny, atrakcyjność),
      do wyboru w UI jako gotowy zestaw albo do wgrania własny.
- [x] T0.8 (P1) PRO zawsze liczy pełny sezon (dwie rundy, lustro).

**Format danych PRO**

Plik konkursowy (`--input`) zostaje bez zmian. Dodatkowe pliki są opcjonalne: bez nich PRO liczy tyle,
ile się da (np. bez `referees.json` nie obsadza sędziów). Format czterech plików (`teams.json`,
`referees.json`, `calendar.json`, `timeslots.json`) opisuje [`data/README.md`](../data/README.md).
Nie używamy pola `schema_version` ani mechanizmu wersjonowania schematu.

Pliki można sprawdzić bez uruchamiania solvera:

```bash
python solve.py --validate-data --teams ../data/teams.json --referees ../data/referees.json \
  --calendar ../data/calendar.json --timeslots ../data/timeslots.json
```

Wynik walidacji to kod `0` i potwierdzenie na stdout albo kod `2` i czytelne błędy po polsku na stderr.
Można podać dowolny podzbiór plików. Podanie ich wraz z `--input` i `--output` waliduje je przed
uruchomieniem solvera. W `--pro` `teams.json` zasila oceny, cele i życzenia Etapu 2, `calendar.json`
daty kolejek, `timeslots.json` przydział godzin, a `referees.json` obsadę meczów. Przydział sędziów
wymaga również `teams.json` (miasta i współrzędne stadionów); jeśli sędziowie mają daty niedostępności,
wymaga też dat meczów, zwykle z `calendar.json`.

**Etap 1. Kalendarz (kolejki -> daty)**
- [x] T1.1 (P1) Wczytanie `calendar.json` (albo danych z UI): sezon, zakazane okresy, okna FIFA.
- [x] T1.2 (P1) Przypisanie kolejek do weekendów po kolei. Gdy weekendów brakuje: kolejki w tygodniu
      (wtorek/środa), a gdy i to nie wystarcza – czytelny komunikat, ile terminów brakuje.
- [x] T1.3 (P2) Tygodnie europejskich pucharów (wt/śr Liga Mistrzów, czw Liga Europy/Konferencji) jako dane
      do odpoczynku drużyn w etapie 3.
- [x] T1.4 (P2) Święta lokalne: data + miasto/drużyna -> miękkie życzenie „u siebie” w kolejce najbliższej dacie
      (np. 1 sierpnia Warszawa, 4 grudnia Barbórka – Górnik Zabrze).

**Etap 2. Pary i gospodarze – nowe cele miękkie**
- [x] T2.1 (P1) Ocena atrakcyjności (dane z `teams.json`) meczu 0–100: rating obu drużyn, kibice na stadionie, widzowie TV,
      wypełnienie stadionu, trend frekwencji z 10 lat (nachylenie prostej), premia za derby i stawkę.
      Wagi i premie konfiguruje się w `teams.json`; wynik meczu jest zapisywany w polu `attractiveness`.
- [x] T2.2 (P1) Równomierne hity: „hit” = atrakcyjność powyżej progu; ograniczenie liczby hitów na kolejkę
      (albo kara za odchylenie od średniej).
      Próg jest konfigurowalny (domyślnie 70), a miękki cel minimalizuje odchylenie od średniej liczby hitów.
- [x] T2.3 (P2) Mecze o stawkę: pary `championship_fight` i `relegation_fight` w ostatnich 3–5 kolejkach
      sezonu (cel miękki z wagą).
      Domyślnie premiowane są ostatnie 4 kolejki; zakres 3–5 i waga są konfigurowalne.
- [x] T2.4 (P2) Życzenia klubów: przebudowa stadionu (same wyjazdy w zakresie dat – istniejący `home_forbidden`
      na zakresie), wydarzenie na stadionie w danym dniu, wspólny stadion dwóch drużyn (nigdy obie u siebie
      w tej samej kolejce – istniejąca para ochrony).
      Życzenia datowe wymagają `calendar.json`; `away_only` i współdzielony stadion są twarde, a życzenie gry u siebie miękkie.
- [x] T2.5 (P1) Kolejność celów: twarde reguły -> przerwy (z małym luzem względem najlepszego wyniku) ->
      cele PRO, żeby PRO nie psuło jakości terminarza.
      Solver najpierw minimalizuje przerwy, a potem dopuszcza domyślnie najwyżej 1 dodatkową przerwę dla celów PRO.

**Etap 3. Godziny (mecze -> sloty)**
- [x] T3.1 (P1) Wczytanie `timeslots.json` (domyślnie zestaw Ekstraklasy). Liczba slotów musi wystarczyć na
      mecze kolejki, inaczej czytelny komunikat.
- [x] T3.2 (P1) Model przydziału na cały sezon: maksymalizuj suma(atrakcyjność meczu × wartość slotu),
      jeden mecz na slot.
- [x] T3.3 (P1) Sprawiedliwość TV: każda drużyna ma co najmniej X i najwyżej Y meczów w slotach top w sezonie
      (realny zapis w umowach telewizyjnych).
- [x] T3.4 (P2) Europejskie puchary: drużyna grająca w pucharach nie gra w pt/pn, z odpoczynkiem co najmniej
      2 dni po meczu czwartkowym i przed meczem we wtorek/środę.
- [x] T3.5 (P2) Oświetlenie: drużyna bez oświetlenia nie gra wieczorem u siebie w miesiącach zimowych.
- [x] T3.6 (P2) Bezpieczeństwo: dwa mecze podwyższonego ryzyka w tym samym mieście nie tego samego dnia
      (obciążenie policji).
- [x] T3.7 (P3) Strefy czasowe drużyn: godzina meczu w akceptowanym oknie lokalnym obu drużyn
      (dla ligi krajowej nieaktywne, ważne przy rozgrywkach międzynarodowych).
      Pozostaje nieaktywne dla ligi krajowej; nie zdefiniowano jeszcze okien godzinowych rozgrywek międzynarodowych.

Wynik PRO uzupełnia mecz o `day`, `time`, `slot_value` i czytelne `slot` (`dzień GG:MM`); gdy dostępny
jest kalendarz, `date` wskazuje rzeczywisty dzień wybranego slotu. Sloty rezerwowe minimalizowane są przed
optymalizacją atrakcyjności. Limity TV konfiguruje się w `timeslots.json` (`tv_top_min_per_team`, `tv_top_max_per_team`),
domyślnie 15–23 meczów top na drużynę. Sloty top to te z `value: 3`.

**Uwagi Etapu 3:** README nie podawało wartości X/Y dla umów TV, więc przyjęto konfigurowalne domyślne
15–23; dla lig krótszych od pełnego sezonu granice są ograniczane do liczby meczów drużyny. T3.7 pozostaje
nieaktywne zgodnie z zakresem ligi krajowej.

**Etap 4. Sędziowie**
- [x] T4.1 (P1) Wczytanie `referees.json`: identyfikator, miasto (nazwa + współrzędne), rating, niedostępność.
- [x] T4.2 (P1) Twarde: sędzia nie prowadzi meczu drużyny ze swojego miasta, jeden mecz na kolejkę.
- [x] T4.3 (P2) Najlepsi sędziowie do meczów o największej wadze (atrakcyjność + stawka, nie sam rating drużyn).
- [x] T4.4 (P2) Ta sama drużyna nie u tego samego sędziego częściej niż raz na N kolejek.
- [x] T4.5 (P3) Kilometry: dom -> stadion -> dom, mniejsza waga niż pozostałe cele.

**Uwagi Etapu 4:** opis nie określał N dla rotacji sędziów; przyjęto minimalny odstęp 5 kolejek.
Ocena meczu uwzględnia atrakcyjność z Etapu 2 i dodatkową wagę par walczących o mistrzostwo lub utrzymanie.
Identyfikator sędziego jest zapisywany w polu `referee`; kilometry są kryterium rozstrzygającym przydziały
o tej samej ocenie. Przydział jest opcjonalny: bez `--referees` wynik nie zawiera obsady.

**Etap 5. Raporty i eksport**
- [x] T5.1 (P1) Raport sprawiedliwości na drużynę: wzór dom/wyjazd, przerwy, mecze w slotach top, kilometry.
- [x] T5.2 (P1) Wykres hitów na kolejkę (pokazuje równomierność).
- [x] T5.3 (P2) Eksport CSV i iCal (kalendarz klubu do telefonu).
- [x] T5.4 (P2) „Dlaczego tak?” – dla wybranego meczu lista reguł, które ustaliły jego termin.

Wynik PRO z `POST /solve` oraz z CLI zawiera obiekt `reports`: `teams` (wzór `H` = u siebie,
`A` = wyjazd, `-` = pauza; liczba przerw oznacza kolejne rundy z tą samą stroną; mecze w slotach
o wartości co najmniej 3, wyjazdy i szacowane kilometry) oraz `hits_by_round`
(liczba meczów z atrakcyjnością powyżej `hit_threshold` w każdej kolejce). Kilometry wyjazdów są
szacowane jako podróż w obie strony po linii wielkiego koła ze współrzędnych stadionów; przy brakujących
współrzędnych `travel_km` ma wartość `null`, a `travel_complete` jest `false`.

Eksporty i wyjaśnienia są dostępne przez API backendu, bez zmian UI:

```json
POST /export/csv
{"schedule":{"matches":[...]}}

POST /export/ical
{"schedule":{"matches":[...]}, "team":"Lech Poznań"}

POST /explain-match
{"schedule":{"matches":[...]}, "round":1, "home":"Lech Poznań", "away":"Legia Warszawa"}
```

CSV zwraca cały terminarz lub mecze wskazanej drużyny (`team`). iCal wymaga drużyny i dat z kalendarza
PRO; godziny są zapisane jako lokalny czas bez strefy, aby kalendarz telefonu zastosował lokalną strefę
użytkownika. Do wyjaśnienia można dołączyć pola `constraints`, `teams_data`, `calendar_data` i
`timeslots_data`, aby podać warunki wejściowe użyte przy układaniu terminarza. Wyjaśnienie zwraca dane
meczu, znane reguły i cele dotyczące terminu oraz ograniczenie
interpretacji: to lista reguł mających zastosowanie, nie dowód, że jedna z nich samodzielnie wymusiła
wybór. Odpowiedź raportów zawiera dane gotowe do narysowania wykresu hitów na kolejkę.

**Uwagi Etapu 5:** opis nie rozstrzygał, czy kilometry mają oznaczać podróże klubów czy sędziów; raport
pokazuje szacowaną podróż klubu na mecze wyjazdowe. Solver nie zapisuje śladu przyczynowego wyboru slotu,
więc „Dlaczego tak?” opisuje zastosowane reguły i cele, bez przypisywania im nieudowodnionej przyczynowości.

**Etap 6. UI**
- [ ] T6.1 (P1) Przełącznik BASIC/PRO.
- [ ] T6.1a (P1) Wgrywanie każdego pliku osobno (`teams`, `referees`, `calendar`, `timeslots`) z podglądem
      i komunikatami walidacji; pobranie aktualnej wersji jako JSON.
- [ ] T6.1b (P1) Kalendarz w UI: zaznaczanie przerw reprezentacyjnych, tygodni pucharów, świąt i przerwy
      zimowej na widoku miesięcy (to samo, co w `calendar.json`).
- [ ] T6.1c (P2) Edycja sędziów i slotów w tabeli (dodaj/usuń wiersz), gotowy zestaw „Ekstraklasa” do wyboru.
- [ ] T6.2 (P1) Postęp na żywo: najlepsza dotychczasowa liczba przerw i etap, ciekawostki w trakcie liczenia
      (np. liczba możliwych wyborów gospodarzy dla tej ligi, minimum przerw n−2 i dlaczego).
- [ ] T6.3 (P1) Widok kalendarza (kolejka -> daty -> godziny, kolorem atrakcyjność) i widok drużyny.
- [ ] T6.4 (P2) Mapa meczów kolejki i tras sędziów.
- [ ] T6.5 (P2) Scenariusz „co jeśli”: zmiana jednego warunku i podgląd różnic względem poprzedniej wersji
      (wykorzystuje tryb K23 – jak najmniej zmian).

**Etap 7. Prezentacja**
- [ ] T7.1 (P1) Scenariusz demo na 10 minut: BASIC (195/195) -> przełącznik PRO -> kalendarz z przerwami ->
      godziny i hity -> sędziowie -> zmiana w trakcie sezonu.
- [ ] T7.2 (P1) Slajd „jak to działa”: wzory dom/wyjazd, minimum n−2, etapy PRO.