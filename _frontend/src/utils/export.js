// Eksport wyniku po stronie przeglądarki: JSON (format solvera), CSV, iCal. PDF = wydruk strony.
import { downloadText } from './files.js';

const safe = (s) => String(s).replace(/[^\p{L}\p{N} ._-]/gu, '').trim().replace(/\s+/g, '_') || 'terminarz';

export function exportJson(result, name) {
  downloadText(`${safe(name)}.json`, JSON.stringify(result, null, 2));
}

export function exportCsv(result, name) {
  const head = ['kolejka', 'data', 'godzina', 'gospodarz', 'gosc', 'sedzia', 'atrakcyjnosc'];
  const rows = result.matches.map((m) => [m.round, m.date || '', m.time || '', m.home, m.away, m.referee?.name || '', m.attractiveness ?? '']);
  const esc = (v) => (/[;"\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
  downloadText(`${safe(name)}.csv`, '﻿' + [head, ...rows].map((r) => r.map(esc).join(';')).join('\n'), 'text/csv');
}

export function exportIcal(result, name, team) {
  const pad = (n) => String(n).padStart(2, '0');
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//PZPN//Planer terminarzy//PL', 'CALSCALE:GREGORIAN'];
  result.matches.filter((m) => m.date && (!team || m.home === team || m.away === team)).forEach((m, i) => {
    const [y, mo, d] = m.date.split('-').map(Number);
    const [hh, mm] = (m.time || '18:00').split(':').map(Number);
    const start = `${y}${pad(mo)}${pad(d)}T${pad(hh)}${pad(mm)}00`;
    const end = `${y}${pad(mo)}${pad(d)}T${pad(Math.min(23, hh + 2))}${pad(mm)}00`;
    lines.push('BEGIN:VEVENT', `UID:${safe(name)}-${m.round}-${i}@pzpn-planer`, `DTSTART;TZID=Europe/Warsaw:${start}`, `DTEND;TZID=Europe/Warsaw:${end}`,
      `SUMMARY:${m.home} – ${m.away} (${m.round}. kolejka)`, 'END:VEVENT');
  });
  lines.push('END:VCALENDAR');
  downloadText(`${safe(name)}${team ? '_' + safe(team) : ''}.ics`, lines.join('\r\n'), 'text/calendar');
}

export function exportPdf() { window.print(); }
