import { useMemo, useState } from 'react';
import { EVENT_TYPES, MONTH_NAMES, WEEKDAY_SHORT, buildEventIndex, seasonMonths } from '../utils/calendar.js';
import { IconBlock, IconGlobe, IconPin, IconSnow, IconStar, IconTrophy } from './Icons.jsx';

const ICONS = { win: IconSnow, fifa: IconGlobe, cup: IconTrophy, hol: IconStar, loc: IconPin, foreign: IconGlobe, custom: IconBlock };

/** Widok miesiąca z wydarzeniami z calendar.json. Klik w dzień blokuje go/odblokowuje (customBlocked). */
export default function BlockedCalendar({ calendar, customBlocked, onToggleDay }) {
  const months = useMemo(() => seasonMonths(calendar), [calendar]);
  const index = useMemo(() => buildEventIndex(calendar), [calendar]);
  const [mi, setMi] = useState(() => Math.min(2, months.length - 1));
  const [visible, setVisible] = useState(() => Object.fromEntries(EVENT_TYPES.map((t) => [t.key, true])));
  const m = months[Math.min(mi, months.length - 1)] || { year: 2026, month: 0 };

  const first = new Date(m.year, m.month, 1);
  const offset = (first.getDay() + 6) % 7;
  const len = new Date(m.year, m.month + 1, 0).getDate();
  const cells = [];
  for (let i = 0; i < offset; i++) cells.push(null);
  for (let d = 1; d <= len; d++) {
    const key = `${m.year}-${String(m.month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    const ev = { ...(index[key] || {}), ...(customBlocked[key] ? { custom: 'Zablokowane ręcznie' } : {}) };
    const types = EVENT_TYPES.filter((t) => ev[t.key] && visible[t.key]);
    cells.push({ d, key, types, title: types.map((t) => ev[t.key]).join(', ') || 'Dzień dostępny' });
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }} role="group" aria-label="Filtry wydarzeń">
        {EVENT_TYPES.map((t) => {
          const on = visible[t.key];
          const Icon = ICONS[t.key];
          return (
            <button key={t.key} type="button" aria-pressed={on} onClick={() => setVisible({ ...visible, [t.key]: !on })}
              style={{ display: 'flex', alignItems: 'center', gap: 8, height: 40, padding: '0 14px', borderRadius: 999, border: `1px solid ${t.color}`, background: on ? t.tint : '#fff', color: on ? 'var(--ink)' : 'var(--muted)', fontSize: 13, fontWeight: 600, opacity: on ? 1 : 0.7 }}>
              <Icon size={16} color={t.color} />{t.name}
            </button>
          );
        })}
      </div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <button type="button" className="icon-btn" aria-label="Poprzedni miesiąc" disabled={mi === 0} onClick={() => setMi(mi - 1)}>‹</button>
        <span style={{ fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 22 }}>{MONTH_NAMES[m.month]} {m.year}</span>
        <button type="button" className="icon-btn" aria-label="Następny miesiąc" disabled={mi >= months.length - 1} onClick={() => setMi(mi + 1)}>›</button>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))', gap: 6 }}>
        {WEEKDAY_SHORT.map((w) => <span key={w} style={{ fontSize: 12, fontWeight: 600, color: 'var(--muted)', textAlign: 'center', padding: '4px 0' }}>{w}</span>)}
        {cells.map((c, i) => c ? (
          <button key={c.key} type="button" title={c.title} aria-label={`${c.d} ${MONTH_NAMES[m.month]}: ${c.title}`} aria-pressed={!!customBlocked[c.key]} onClick={() => onToggleDay(c.key)}
            style={{ height: 86, borderRadius: 10, border: `1px solid ${c.types[0] ? c.types[0].color + '55' : '#EEE8E6'}`, background: c.types[0] ? c.types[0].tint : '#fff', padding: 8, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', alignItems: 'stretch', textAlign: 'left' }}>
            <span style={{ fontSize: 14, fontWeight: 600 }}>{c.d}</span>
            <span style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
              {c.types.map((t) => { const Icon = ICONS[t.key]; return <Icon key={t.key} size={18} color={t.color} />; })}
            </span>
          </button>
        ) : <span key={`e${i}`} />)}
      </div>
    </div>
  );
}
