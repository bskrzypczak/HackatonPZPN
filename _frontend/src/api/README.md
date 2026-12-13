# Warstwa API

Moduł `index.js` udostępnia jeden interfejs ekranom aplikacji i wybiera backend HTTP albo mock.
Obie implementacje powinny zachowywać ten sam kontrakt.

| Plik | Rola |
|---|---|
| `config.js` | Odczytuje konfigurację API i trybu mock z ustawień Vite. |
| `http-backend.js` | Mapuje metody interfejsu API na endpointy backendu. |
| `http.js` | Wysyła żądania HTTP i normalizuje błędy API. |
| `index.js` | Wybiera implementację oraz obsługuje odpytywanie zadań. |
| `mock-backend.js` | Udostępnia lokalny backend demonstracyjny i przechowuje plany. |
| `mock-generator.js` | Tworzy przykładowe terminarze dla trybu demonstracyjnego. |

Kontrakty żądań i odpowiedzi opisuje [`../../API.md`](../../API.md).
