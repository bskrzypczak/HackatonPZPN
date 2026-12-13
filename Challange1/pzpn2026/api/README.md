# Narzędzia API uczestników

Przykładowy klient pobiera test z API, uruchamia wskazane polecenie solvera i odsyła wynik.
Skrypty operujące na API wymagają lokalnej konfiguracji z `API_URL` i `API_KEY`.

| Plik | Rola |
|---|---|
| `client.py` | Pobiera zadanie, uruchamia solver i wysyła wynik do API. |
| `run.py` | Odczytuje `.env` i uruchamia klienta z poleceniem `solve.py`. |
| `run_missing.py` | Sprawdza status API i uruchamia testy, których zespół jeszcze nie zaliczył. |
| `solve.py` | Samodzielna implementacja solvera i jego interfejsu CLI. |

Skrypty `run.py` i `run_missing.py` łączą się z zewnętrznym API; testy jednostkowe nie wymagają ich
uruchamiania.
