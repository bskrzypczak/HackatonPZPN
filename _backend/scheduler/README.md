# Moduly terminarza

Pakiet `scheduler` buduje i rozwiązuje model ligi, a w trybie PRO dopisuje daty, godziny, sędziów i raporty.
Główne wejście CLI znajduje się w `cli.py`; dane i model solvera są współdzielone przez pozostałe moduły.

| Plik | Rola |
|---|---|
| `__init__.py` | Opis pakietu terminarza. |
| `calendar.py` | Wyznacza daty kolejek z kalendarza i dopisuje je do wyniku. |
| `canonical.py` | Buduje kołowy szablon par oraz szuka etykietowania z minimalną liczbą przerw. |
| `cli.py` | Obsługuje CLI, budżety czasu, przebieg solvera i kolejne etapy PRO. |
| `clock.py` | Udostępnia zegar procesu używany do limitów czasu. |
| `explain.py` | Wyznacza i redukuje zestaw warunków powodujących sprzeczność. |
| `instance.py` | Parsuje wejściowy JSON do obiektu `Inst`. |
| `lns.py` | Poprawia terminarz w trybie przeliczania sezonu K23. |
| `model.py` | Definiuje zmienne CP-SAT i podstawowe reguły strukturalne. |
| `patterns.py` | Szuka układów dom/wyjazd z małą liczbą przerw i buduje wariant „twin”. |
| `pro_data.py` | Waliduje pliki danych PRO: drużyn, sędziów, kalendarza i slotów. |
| `pro_objectives.py` | Przygotowuje atrakcyjność meczów oraz miękkie cele terminarza PRO. |
| `referees.py` | Przydziela sędziów do meczów i sprawdza ograniczenia obsady. |
| `reports.py` | Buduje raporty, wyjaśnienia meczów oraz eksport CSV/iCalendar. |
| `rules.py` | Rejestruje twarde i miękkie warunki ligi. |
| `search.py` | Konfiguruje CP-SAT i zapisuje najlepsze znalezione rozwiązanie. |
| `timeslots.py` | Przydziela mecze do dostępnych terminów i godzin. |

Algorytmy solvera i znaczenie reguł są opisane szerzej w [`../README.md`](../README.md).
