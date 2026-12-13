# Planer terminarzy – frontend

Interfejs operatora: strona główna z zapisanymi planami, kreator nowego terminarza (rozgrywki, drużyny,
sędziowie, terminy w tygodniu, dni bez meczów), podsumowanie, ekran generowania i wynik (kalendarz albo
lista, przeliczanie od kolejki, eksport, zapis).

React 18 + Vite, bez bibliotek UI. Działa od razu bez backendu (wbudowany mock).

## Uruchomienie

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
npm run build        # wersja produkcyjna w dist/
```

Z backendem: skopiuj `.env.example` do `.env` i ustaw `VITE_API_URL=http://localhost:8000`.
Bez tego (albo z `VITE_USE_MOCK=true`) wszystko liczy mock w przeglądarce, a ekran generowania
pokazuje dopisek „tryb demo, bez backendu”. Kontrakt z backendem: [`API.md`](API.md).

## Grafiki

Logo PZPN i herby wrzuca się do `public/assets/` – nazwy plików są w
[`public/assets/README.md`](public/assets/README.md). Do tego czasu widać zastępcze znaki.

## Struktura

```
src/
  api/            warstwa danych: index.js (jedno wejście), http-backend.js (prawdziwy backend),
                  mock-backend.js + mock-generator.js (mock z tym samym interfejsem), http.js (fetch, błędy)
  components/     TopBar, Logo, Crest (herb z zastępczym znakiem), Modal, FileDrop (wgrywanie JSON),
                  WeekSlotsEditor (tydzień z meczami), BlockedCalendar (miesiąc z wydarzeniami),
                  LoadingOverlay (ekran generowania), Icons
  pages/          HomePage, PlannerPage (z oknem podsumowania), ResultPage
  state/          AppState (stan kreatora i wyniku), payload.js (składanie zadania dla backendu),
                  useGenerator.js (start + odpytywanie zadania), router.js (routing po #hash)
  utils/          calendar, timeslots (konwersja edytor <-> timeslots.json), facts (ciekawostki),
                  export (JSON, CSV, iCal, PDF), files (wczytywanie JSON)
  config/assets.js  ścieżki grafik, slug drużyny, barwy zastępczych herbów
  mock/sample/    dane przykładowe Ekstraklasy (kopie plików z data/), używane jako domyślne
```

## Jak to płynie

1. Kreator trzyma wszystko w `AppState.planner`. Wgrane pliki są od razu sprawdzane przez `api.validateData`.
2. „Dalej” otwiera podsumowanie, „Generuj terminarz” woła `buildPayload` i `api.startGeneration`.
3. `useGenerator` odpytuje `api.getJob` co sekundę i pokazuje etap, postęp i ciekawostki.
4. Wynik trafia do `AppState.result` i na ekran `#/result`. Zapisany plan otwiera się pod `#/plan-view/<id>`.

## Raport transportowy

Raport PRO zawiera osobne prośby o pociąg PKP Intercity i autobus komunikacji miejskiej dla każdego hitu.
Pociąg pomijamy w obrębie tego samego miasta i na trasach krótszych niż 50 km; autobus pozostaje.
CSV jest rozdzielany średnikami i zapisany jako UTF-8 z BOM. Zapisane starsze plany bez
`reports.transport_requests` nie mają eksportu — przycisk jest wyłączony z podpowiedzią „Wygeneruj plan ponownie”.

## Skróty w edytorze tygodnia

Klik w wolne miejsce dnia dodaje mecz (2 h), przeciąganie przesuwa go co 15 minut (także między dniami),
klik w mecz zmienia atrakcyjność (niski, średni, top, rezerwa), Delete usuwa zaznaczony mecz.
