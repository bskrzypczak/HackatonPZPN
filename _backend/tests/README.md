# Testy backendu

Testy sprawdzają solver, API operatora i planera oraz dodatkowe etapy PRO. Uruchomienie z katalogu
`_backend`: `python -m pytest`; testy oznaczone jako wolne można uruchomić przez `python -m pytest -m slow`.

| Plik | Zakres |
|---|---|
| `conftest.py` | Wspólne fixture'y i konfiguracja pytest. |
| `generators.py` | Generatory instancji używane w testach własnościowych. |
| `test_api.py` | Kontrakt HTTP planera, zadania, anulowanie i zapis planów. |
| `test_app.py` | Żądania i walidacja aplikacji operatora. |
| `test_calendar.py` | Daty kolejek, kalendarz i ograniczenia dostępności. |
| `test_cli.py` | Zachowanie CLI w trybach BASIC i PRO. |
| `test_contradictions.py` | Poprawność i nieredukowalność raportowanych sprzeczności. |
| `test_edge_cases.py` | Błędne lub małe wejścia, pauzy i ograniczony czas solvera. |
| `test_patterns.py` | Skróty oparte na wzorach dom/wyjazd i ich bezpieczne warunki użycia. |
| `test_properties.py` | Losowe instancje wykonalne z konstrukcji. |
| `test_pro_data.py` | Walidacja plików wejściowych PRO. |
| `test_pro_fixes.py` | Regresje dotyczące sezonu lustrzanego, slotów i limitu sędziów. |
| `test_pro_objectives.py` | Atrakcyjność meczów i cele miękkie PRO. |
| `test_public_and_performance.py` | Zgodność z testami publicznymi i limity wydajności. |
| `test_referees.py` | Przydział sędziów, dostępność, odpoczynek i limity sezonowe. |
| `test_regression_detection.py` | Wykrywa regresję po usunięciu reguły bezpieczeństwa. |
| `test_reports.py` | Raporty, wyjaśnienia i eksport wyników. |
| `test_rules.py` | Reguły terminarza, przerwy, lustro i przypadki sprzeczne. |
| `test_timeslots.py` | Przydział slotów oraz ich ograniczenia kalendarzowe. |
