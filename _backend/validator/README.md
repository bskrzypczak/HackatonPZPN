# Walidator danych konkursowych

Ten pakiet sprawdza wejście, wynik solvera i odpowiedź jury bez uruchamiania OR-Tools. Jest używany przez
`python -m validator` oraz skrypty testujące; format danych i warunki opisuje nadrzędny
[`README.md`](../README.md).

| Plik | Rola |
|---|---|
| `__init__.py` | Udostępnia publiczne funkcje walidacji. |
| `__main__.py` | Parsuje argumenty CLI i drukuje werdykt. |
| `catalog.py` | Definiuje katalog warunków i ich reguł punktacji. |
| `checks.py` | Sprawdza terminarz względem warunków twardych i miękkich. |
| `core.py` | Łączy parsowanie, weryfikację, ocenę i werdykt. |
| `instance.py` | Parsuje i waliduje wejściową instancję ligi. |
| `io.py` | Bezpiecznie wczytuje pliki JSON i uruchamia walidację plików. |
| `result.py` | Parsuje wynik solvera i przygotowuje podsumowanie zgłoszenia. |
