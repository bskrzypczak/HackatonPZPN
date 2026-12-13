# False9: terminarz ligi (PZPN Innovation Hub Hackathon 2026, Challenge 1)

# Pisał człowiek a nie AI przeczytajcie chociaz wstep plis

Program układa terminarz ligi „każdy z każdym” zgodnie z kartą zadania albo udowadnia, że się nie da, i wtedy wskazuje minimalny zestaw warunków, które się wykluczają. Licencja MIT.

## Kilka słów od nas

Jako, ze podczas oceny kodu nie bedziemy mogli porozmiawiac z Wami, to chcielismy wrzucic kilka słów (nie od AI) ktore fajnie jak przeczytacie. Ponizej wrzucamy wam instrukcje opdalenia i krotkie opisy plikow z wersji **BASIC** bo to ją byśmy chcieli
Wam pokazać jako kod sprawdzony. Nasze wyzwanie trochę skreciło w kierunku dodatków i fajerwerków a nie samego problemu matemtycznego dlatego nasz projekt nie byl do konca zgodnie ze sztuką rozwijany i nie dajemy gwarancji, ze w kodzie featurow PRO bedzie wszystko clean :) . Raczej powinno byc git ale nie sprawdzalismy tego tak dokladnie jak BASIC. No i dzieki za wsparcie i pomysly co warto dodac!

## Co prosimy oceniać

Rozwiązanie konkursowe to **tryb BASIC**. To on jest w obrazie Dockera (`ENTRYPOINT ... --basic`) i to on zdobywa punkty z testów. Kod, który się na niego składa:

| Plik | Co robi |
|---|---|
| `_backend/solve.py` | Wejście programu: `--input` i `--output` |
| `_backend/Dockerfile`, `requirements.txt` | Obraz do oceny (Python 3.11, OR-Tools) |
| `_backend/scheduler/cli.py` | Przebieg: budżet czasu, kolejne próby, zapis wyniku |
| `_backend/scheduler/instance.py` | Wczytanie danych zadania |
| `_backend/scheduler/model.py` | Zmienne modelu i reguły strukturalne (H2, H3, pauzy, lustro, przerwy) |
| `_backend/scheduler/rules.py` | Reguły z karty (H4–H6, K6–K8, K13–K18, K23). Nowa reguła to jedna funkcja z dekoratorem |
| `_backend/scheduler/patterns.py`, `canonical.py` | Skrót do minimalnej liczby przerw (wzory z metody kołowej) |
| `_backend/scheduler/lns.py` | Przeliczanie w trakcie sezonu (K23) |
| `_backend/scheduler/explain.py` | Minimalny zestaw sprzecznych warunków (K19, K20) |
| `_backend/scheduler/search.py`, `clock.py` | Ustawienia solvera, zegar, zapis każdego lepszego wyniku |
| `_backend/tests/` | Testy (opis niżej) |

`cli.py` obsługuje oba tryby, ale w BASIC moduły PRO są tylko importowane i nie biorą udziału w obliczeniach.

Wszystko inne to **tryb PRO**, dodatek, który pokazujemy na prezentacji: `pro_data.py`, `pro_objectives.py`, `calendar.py`, `timeslots.py`, `referees.py`, `reports.py`, folder `data/` i frontend w `_frontend/`. Aplikacja operatora do pokazu (K31) to `_backend/app.py` ze stroną `app_page.html`.

## Uruchomienie

Wymagany Python 3.11 lub nowszy. Wszystkie polecenia uruchamiamy z folderu `_backend`.

**Lokalnie:**
```bash
pip install -r requirements.txt
python solve.py --input dane.json --output wynik.json
```
Rodzaj testu program rozpoznaje z danych (`scored`, `mode`). Opcjonalnie: `--time-limit SEKUNDY` i `--verbose` (postęp na stderr).

**W Dockerze, w warunkach oceny:**
```bash
docker build -t pzpn-scheduler .
docker run --rm --user 10000 --read-only --network none --cpus 2 --memory 1g --tmpfs /tmp \
  -v "$PWD/public_tests:/in:ro" -v "$PWD/out:/out" \
  pzpn-scheduler --input /in/L5/L5_01.input.json --output /out/L5_01.json
```
Folder `out` musi być zapisywalny dla UID 10000 (`mkdir -p out && chmod 777 out`).

**Testy jawne z walidatorem:**
```bash
python run_public_tests.py        # lokalnie
python run_docker_tests.py        # w Dockerze, z limitami jury
```
Nasze wyniki wszystkich testów jawnych są w folderze `wyniki_testow_jawnych/`.

**Testy (K33):**
```bash
pip install -r requirements-dev.txt
python -m pytest                  # szybkie testy
python -m pytest -m slow          # testy jawne i wydajność
```
Testy losowe mają stałe ziarna. Inną próbkę można wylosować przez `PROP_SEED_OFFSET=100 python -m pytest tests/test_properties.py`. Opis każdego pliku testów jest w `tests/README.md`.

**Aplikacja operatora (pokaz):**
```bash
python app.py                     # http://localhost:8000
```

## Jak to działa

Same pary „każdy z każdym” to łatwa część, bo załatwia je metoda kołowa (tablice Bergera). Trudno robi się wtedy, gdy dochodzą warunki: telewizja, bezpieczeństwo, zakazy gry u siebie. Wtedy trzeba przeszukiwać. Robi to CP-SAT z Google OR-Tools.

Główna miara jakości to przerwy, czyli dwa mecze z rzędu u siebie albo dwa na wyjeździe. Wiadomo, że w jednej rundzie minimum to n − 2, a w sezonie z rewanżami w lustrze 3n − 6. Dlatego nie szukamy na ślepo: zaczynamy od układów dom/wyjazd, które w to minimum trafiają.

Przebieg BASIC:

1. Wczytujemy dane i ustawiamy budżet czasu zależny od testu (7, 17 albo 50 s, z zapasem do limitów jury). Zegar rusza przed załadowaniem OR-Tools.
2. Budujemy model: „drużyna i gra u siebie z j w kolejce r” i dokładamy reguły z karty. Przy dwóch rundach modelujemy tylko pierwszą, bo druga jest jej lustrem.
3. Jeśli test punktuje warunki miękkie (K6–K8), najpierw próbujemy je spełnić. Jeśli się nie da, liczymy bez nich.
4. Przy minimalizacji przerw najpierw próbujemy skrótu: gotowe wzory z metody kołowej, do których solver tylko przypisuje drużyny. Jeśli się uda, wynik jest udowodnione optymalny. Jeśli nie, próbujemy szybkiego modelu „bliźniaków” (pary drużyn o odwrotnym układzie), a potem pełnego modelu, który musi go pobić.
5. Przy przeliczaniu w trakcie sezonu (K23) startujemy od starego terminarza i poprawiamy go kawałkami (LNS): najpierw naprawiamy złamane warunki, potem szukamy mniejszej liczby zmian.
6. Gdy terminarza nie ma, solver wskazuje warunki, które się gryzą, a my usuwamy z tej listy po jednym, aż zostanie zestaw nieredukowalny.
7. Każdy lepszy wynik od razu zapisujemy atomowo na dysk, więc w chwili limitu zawsze jest plik z najlepszym dotąd terminarzem.

## Tryb PRO w kilku zdaniach

PRO układa cały sezon Ekstraklasy (18 drużyn, dwie rundy) w około 45 s, w kolejnych etapach: przerwy (48, czyli minimum), kolejność meczów pod widza (hity równo przez sezon, mecze o stawkę na koniec), daty i godziny (puchary, oświetlenie, koncerty, jeden mecz dziennie w mieście, unikanie wielkich meczów zagranicznych), sędziowie (rotacja, najlepsi na najważniejsze mecze, najmniej kilometrów) i raporty (PDF, CSV, iCal, prośby transportowe do PKP i komunikacji miejskiej). Szczegóły są w `_backend/README.md` i `data/README.md`.

Do testowania trybu PRO uzywalismy wymyslonych danych, znajduja sie one w folderze data. Mozna tez na stronie wgrywac swoje wlasne, ale nie jest to konieczne.
