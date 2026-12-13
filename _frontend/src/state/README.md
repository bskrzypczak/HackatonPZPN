# Stan aplikacji

Moduły te przechowują konfigurację kreatora i wynik oraz łączą widoki z kontraktem API i nawigacją.

| Plik | Rola |
|---|---|
| `AppState.jsx` | Definiuje kontekst aplikacji, rozgrywki i początkowy stan kreatora. |
| `payload.js` | Tłumaczy stan kreatora na żądanie generowania backendu. |
| `router.js` | Obsługuje nawigację i odczyt tras z hasha URL. |
| `useGenerator.js` | Uruchamia, odpytuje i anuluje generowanie terminarza. |
