// Edytor tygodnia pracuje na slotach { id, day: 0..6 (pon..nd), h: godzina dziesiętna, v: 0 niski | 1 średni | 2 top | 3 rezerwa }.
// Do backendu i z pliku: format timeslots.json ({ day: 'fri', time: '18:00', value: 1..3, reserve? }).

export const DAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
export const DAY_NAMES = ['Poniedziałek', 'Wtorek', 'Środa', 'Czwartek', 'Piątek', 'Sobota', 'Niedziela'];
export const MATCH_HOURS = 2;

let seq = 0;
export const newSlotId = () => `s${Date.now().toString(36)}${(seq++).toString(36)}`;

export function hoursToTime(h) {
  const hh = Math.floor(h);
  const mm = Math.round((h - hh) * 60);
  return `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`;
}
export function timeToHours(t) {
  const [hh, mm] = String(t).split(':').map(Number);
  return hh + (mm || 0) / 60;
}
export const shortTime = (h) => hoursToTime(h).replace(/^0/, '');

export function slotsFromTimeslots(ts) {
  return (ts?.slots || []).map((s) => ({
    id: newSlotId(),
    day: Math.max(0, DAY_KEYS.indexOf(s.day)),
    h: timeToHours(s.time),
    v: s.reserve ? 3 : Math.min(2, Math.max(0, (s.value || 1) - 1))
  }));
}

export function timeslotsFromSlots(slots, winterMonths = [], options = {}) {
  return {
    ...options, // np. final_rounds_simultaneous, limity TV z wgranego pliku
    slots: [...slots]
      .sort((a, b) => a.day - b.day || a.h - b.h)
      .map((s) => ({
        day: DAY_KEYS[s.day],
        time: hoursToTime(s.h),
        value: s.v === 3 ? 1 : s.v + 1,
        ...(s.v === 3 ? { reserve: true } : {})
      })),
    winter_months: winterMonths
  };
}

/** Pola timeslots.json poza slotami i miesiącami zimowymi (zachowujemy je przy wysyłce do backendu). */
export function timeslotOptions(ts) {
  const { slots, winter_months: winter, ...rest } = ts || {};
  return rest;
}
