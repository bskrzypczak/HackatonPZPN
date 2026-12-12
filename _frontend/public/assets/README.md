# Grafiki

Wrzuć pliki tutaj, a aplikacja podchwyci je automatycznie (bez zmian w kodzie, po odświeżeniu strony).
Dopóki pliku nie ma, pokazujemy zastępczy znak: „Logo PZPN” albo skrót klubu w jego barwach.

## Logo

`logo/pzpn.svg` (preferowane) albo `logo/pzpn.png` – kwadrat, przezroczyste tło, najlepiej jasne na bordowym tle.

## Herby

`crests/<slug>.svg` albo `crests/<slug>.png` – kwadrat (np. 256×256), przezroczyste tło.
Slug to nazwa drużyny z `teams.json` małymi literami, bez polskich znaków, spacje zamienione na `-`
(funkcja `teamSlug` w `src/config/assets.js`).

| Drużyna | Plik |
| --- | --- |
| Cracovia | `crests/cracovia.png` |
| GKS Katowice | `crests/gks-katowice.png` |
| Górnik Zabrze | `crests/gornik-zabrze.png` |
| Jagiellonia Białystok | `crests/jagiellonia-bialystok.png` |
| Korona Kielce | `crests/korona-kielce.png` |
| Lech Poznań | `crests/lech-poznan.png` |
| Legia Warszawa | `crests/legia-warszawa.png` |
| Motor Lublin | `crests/motor-lublin.png` |
| Piast Gliwice | `crests/piast-gliwice.png` |
| Pogoń Szczecin | `crests/pogon-szczecin.png` |
| Radomiak Radom | `crests/radomiak-radom.png` |
| Raków Częstochowa | `crests/rakow-czestochowa.png` |
| Śląsk Wrocław | `crests/slask-wroclaw.png` |
| Widzew Łódź | `crests/widzew-lodz.png` |
| Wieczysta Kraków | `crests/wieczysta-krakow.png` |
| Wisła Kraków | `crests/wisla-krakow.png` |
| Wisła Płock | `crests/wisla-plock.png` |
| Zagłębie Lubin | `crests/zaglebie-lubin.png` |

Drużyna spoza listy działa tak samo: plik według slugu jej nazwy, a bez pliku dostaje zastępczy znak.
