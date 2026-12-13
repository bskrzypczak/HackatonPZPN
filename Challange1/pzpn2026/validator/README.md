# Walidator konkursowy

Samodzielny pakiet sprawdzający dane testu, terminarz i wynik punktowy. Można go uruchomić poleceniem
`python -m validator --input ... --output ...`; opcjonalny plik `--expected` jest potrzebny do weryfikacji
odpowiedzi jury i punktacji.

| Plik | Rola |
|---|---|
| `__init__.py` | Udostępnia publiczne funkcje i stałe walidatora. |
| `__main__.py` | Obsługuje CLI i drukuje raport tekstowy lub JSON. |
| `catalog.py` | Definiuje katalog warunków konkursowych. |
| `checks.py` | Sprawdza reguły terminarza i warunki punktowane. |
| `core.py` | Koordynuje walidację, wyliczenie punktów i werdykt. |
| `instance.py` | Parsuje wejście testu i sprawdza jego strukturę. |
| `io.py` | Bezpiecznie wczytuje JSON i waliduje zestaw plików. |
| `result.py` | Parsuje wynik solvera i formatuje jego podsumowanie. |
