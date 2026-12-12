// Ścieżki do grafik. Pliki wrzucamy do public/assets (szczegóły: public/assets/README.md).
// Jeśli pliku nie ma, komponenty pokazują zastępczy znak (skrót w barwach klubu / tekst „Logo PZPN”).

export const LOGO_SOURCES = ['/assets/logo/pzpn.svg', '/assets/logo/pzpn.png'];

/** Nazwa drużyny -> slug pliku herbu, np. „Lech Poznań” -> „lech-poznan”. */
export function teamSlug(name) {
  return String(name)
    .toLowerCase()
    .replace(/ł/g, 'l')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export function crestSources(name) {
  const slug = teamSlug(name);
  return [`/assets/crests/${slug}.svg`, `/assets/crests/${slug}.png`];
}

// Barwy i skróty do zastępczych herbów. Drużyna spoza listy dostaje kolor z jej nazwy.
export const TEAM_STYLE = {
  'Cracovia': { code: 'CRA', c1: '#D3122E', c2: '#FFFFFF', tx: '#FFFFFF' },
  'GKS Katowice': { code: 'GKS', c1: '#0A7A3B', c2: '#F5C400', tx: '#FFFFFF' },
  'Górnik Zabrze': { code: 'GÓR', c1: '#1C3F94', c2: '#C8102E', tx: '#FFFFFF' },
  'Jagiellonia Białystok': { code: 'JAG', c1: '#F5C518', c2: '#C8102E', tx: '#1A1A1A' },
  'Korona Kielce': { code: 'KOR', c1: '#D3122E', c2: '#F7C600', tx: '#FFFFFF' },
  'Lech Poznań': { code: 'LEC', c1: '#1F4E9E', c2: '#FFFFFF', tx: '#FFFFFF' },
  'Legia Warszawa': { code: 'LEG', c1: '#0B7A3E', c2: '#C8102E', tx: '#FFFFFF' },
  'Motor Lublin': { code: 'MOT', c1: '#FFD100', c2: '#003DA5', tx: '#1A1A1A' },
  'Piast Gliwice': { code: 'PIA', c1: '#1C3E8A', c2: '#D3122E', tx: '#FFFFFF' },
  'Pogoń Szczecin': { code: 'POG', c1: '#12305E', c2: '#8B1E2D', tx: '#FFFFFF' },
  'Radomiak Radom': { code: 'RAD', c1: '#0F6B3B', c2: '#FFFFFF', tx: '#FFFFFF' },
  'Raków Częstochowa': { code: 'RAK', c1: '#C8102E', c2: '#1D3E8E', tx: '#FFFFFF' },
  'Śląsk Wrocław': { code: 'ŚLĄ', c1: '#00843D', c2: '#FFFFFF', tx: '#FFFFFF' },
  'Widzew Łódź': { code: 'WID', c1: '#C1121F', c2: '#FFFFFF', tx: '#FFFFFF' },
  'Wieczysta Kraków': { code: 'WIE', c1: '#F2C230', c2: '#1A1A1A', tx: '#1A1A1A' },
  'Wisła Kraków': { code: 'WIS', c1: '#D71920', c2: '#1F3C88', tx: '#FFFFFF' },
  'Wisła Płock': { code: 'WPŁ', c1: '#1E5AA8', c2: '#FFFFFF', tx: '#FFFFFF' },
  'Zagłębie Lubin': { code: 'ZAG', c1: '#F07D00', c2: '#0B6E3B', tx: '#1A1A1A' }
};

export function teamStyle(name) {
  if (TEAM_STYLE[name]) return TEAM_STYLE[name];
  let h = 0;
  for (const ch of String(name)) h = (h * 31 + ch.charCodeAt(0)) % 360;
  const code = String(name).replace(/[^A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]/g, '').slice(0, 3).toUpperCase() || '?';
  return { code, c1: `hsl(${h} 55% 38%)`, c2: '#FFFFFF', tx: '#FFFFFF' };
}
