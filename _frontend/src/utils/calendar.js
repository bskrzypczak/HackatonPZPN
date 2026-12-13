// Zamienia calendar.json na mapę dzień -> wydarzenia (do widoku miesiąca i do mocka).

export function iso(d) {
  const y = d.getFullYear(), m = String(d.getMonth() + 1).padStart(2, '0'), day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}
export function parseIso(s) {
  const [y, m, d] = s.split('-').map(Number);
  return new Date(y, m - 1, d, 12);
}
export function eachDay(from, to, fn) {
  const d = parseIso(from), end = parseIso(to);
  while (d <= end) { fn(iso(d)); d.setDate(d.getDate() + 1); }
}
export function addDays(s, n) { const d = parseIso(s); d.setDate(d.getDate() + n); return iso(d); }

export const EVENT_TYPES = [
  { key: 'win', name: 'Przerwa zimowa', color: '#3E4C59', tint: '#E7ECF0' },
  { key: 'fifa', name: 'Przerwa reprezentacyjna', color: '#1D4F91', tint: '#E3ECF8' },
  { key: 'cup', name: 'Puchary europejskie', color: '#8A6500', tint: '#FBF1D3' },
  { key: 'hol', name: 'Święta', color: '#B0122B', tint: '#FBE4E8' },
  { key: 'loc', name: 'Wydarzenia lokalne', color: '#1E6B45', tint: '#E6F4EC' },
  { key: 'foreign', name: 'Mecze zagraniczne', color: '#5B4B8A', tint: '#EEEAF7' },
  { key: 'custom', name: 'Zablokowane ręcznie', color: '#3A3536', tint: '#ECE7E5' }
];

const CUP_NAMES = { UCL: 'Liga Mistrzów', UEL: 'Liga Europy', UECL: 'Liga Konferencji' };

/** { 'YYYY-MM-DD': { win?: 'opis', fifa?: 'opis', cup?: 'opis', hol?: 'opis', loc?: 'opis' } } */
export function buildEventIndex(cal) {
  const idx = {};
  const put = (day, key, label) => {
    const e = (idx[day] = idx[day] || {});
    e[key] = e[key] ? `${e[key]}, ${label}` : label;
  };
  (cal?.blocked || []).forEach((b) => eachDay(b.from, b.to, (d) => put(d, 'win', b.reason || 'Okres bez meczów')));
  (cal?.national_team_windows || []).forEach((w) => eachDay(w.from, w.to, (d) => put(d, 'fifa', w.name || 'Przerwa reprezentacyjna')));
  (cal?.european_dates || []).forEach((e) => (e.dates || []).forEach((d) => put(d, 'cup', `${CUP_NAMES[e.competition] || e.competition} ${e.stage}`)));
  (cal?.public_holidays || []).forEach((h) => put(h.date, 'hol', h.name + (h.avoid ? ' (lepiej nie grać)' : '')));
  (cal?.local_events || []).forEach((l) => put(
    l.date,
    'loc',
    [l.name, l.city, l.team].filter(Boolean).join(' – ')
  ));
  (cal?.foreign_matches || []).forEach((fixture) => put(
    fixture.date,
    'foreign',
    `${fixture.competition}: ${fixture.home} – ${fixture.away}, ${fixture.time}${fixture.confirmed ? '' : ' (godzina szacunkowa)'}`
  ));
  return idx;
}

/** Miesiące sezonu jako [{ year, month }] od startu do końca. */
export function seasonMonths(cal) {
  const start = parseIso(cal?.season?.start || '2026-07-01');
  const end = parseIso(cal?.season?.end || '2027-05-31');
  const out = [];
  const d = new Date(start.getFullYear(), start.getMonth(), 1, 12);
  while (d <= end) { out.push({ year: d.getFullYear(), month: d.getMonth() }); d.setMonth(d.getMonth() + 1); }
  return out;
}

export const MONTH_NAMES = ['Styczeń', 'Luty', 'Marzec', 'Kwiecień', 'Maj', 'Czerwiec', 'Lipiec', 'Sierpień', 'Wrzesień', 'Październik', 'Listopad', 'Grudzień'];
export const MONTH_GEN = ['stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia', 'września', 'października', 'listopada', 'grudnia'];
export const WEEKDAY_SHORT = ['Pn', 'Wt', 'Śr', 'Cz', 'Pt', 'Sb', 'Nd'];
export const WEEKDAY_NAMES = ['Poniedziałek', 'Wtorek', 'Środa', 'Czwartek', 'Piątek', 'Sobota', 'Niedziela'];

export function formatDate(s) {
  const d = parseIso(s);
  return `${d.getDate()}.${String(d.getMonth() + 1).padStart(2, '0')}.${d.getFullYear()}`;
}
export function formatDayLong(s) {
  const d = parseIso(s);
  return `${WEEKDAY_NAMES[(d.getDay() + 6) % 7]}, ${d.getDate()} ${MONTH_GEN[d.getMonth()]}`;
}
export function weekdayIndex(s) { return (parseIso(s).getDay() + 6) % 7; }

/** calendar.json z dodanymi dniami zablokowanymi ręcznie (wysyłane do backendu). */
export function calendarWithCustom(cal, customBlocked) {
  const extra = Object.keys(customBlocked || {}).sort().map((d) => ({ from: d, to: d, reason: 'zablokowane ręcznie' }));
  return { ...cal, blocked: [...(cal?.blocked || []), ...extra] };
}
