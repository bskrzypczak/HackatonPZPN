import { useEffect, useRef } from 'react';
import { DAY_NAMES, MATCH_HOURS, newSlotId, shortTime } from '../utils/timeslots.js';

const HOUR = 44;        // wysokość godziny w px
const START = 11;       // pierwsza godzina na osi
const END = 24;         // koniec osi
const LEVELS = [
  { label: 'Niski', bg: '#EEE8E6', fg: '#3A3536', border: '1px solid #E0D8D6' },
  { label: 'Średni', bg: '#F9DDE2', fg: '#7A1424', border: '1px solid #F1C2CB' },
  { label: 'Top', bg: '#7A1424', fg: '#FFFFFF', border: '1px solid #7A1424' },
  { label: 'Rezerwa', bg: '#FFFFFF', fg: '#5E5859', border: '1.5px dashed #8A8183' }
];
export const SLOT_LEVELS = LEVELS;

/**
 * Tydzień jak w kalendarzu: klik w wolne miejsce dnia dodaje mecz (2 h) o tej godzinie,
 * przeciąganie przesuwa mecz (co 15 min, także między dniami), klik w mecz zmienia atrakcyjność,
 * klawisz Delete/Backspace na zaznaczonym meczu go usuwa.
 */
export default function WeekSlotsEditor({ slots, onChange }) {
  const drag = useRef(null);
  const grid = useRef(null);
  const latest = useRef(slots);
  latest.current = slots;

  useEffect(() => {
    const move = (e) => {
      const d = drag.current; if (!d) return;
      const dx = e.clientX - d.x0, dy = e.clientY - d.y0;
      if (Math.abs(dx) + Math.abs(dy) > 4) d.moved = true;
      if (!d.moved) return;
      let h = Math.round((d.h0 + dy / HOUR) * 4) / 4;
      h = Math.max(START, Math.min(END - MATCH_HOURS, h));
      const colW = grid.current ? grid.current.getBoundingClientRect().width / 7 : 1;
      const day = Math.max(0, Math.min(6, d.day0 + Math.round(dx / colW)));
      onChange(latest.current.map((s) => (s.id === d.id ? { ...s, h, day } : s)));
    };
    const up = () => {
      const d = drag.current; if (!d) return;
      drag.current = null;
      if (!d.moved) onChange(latest.current.map((s) => (s.id === d.id ? { ...s, v: (s.v + 1) % 4 } : s)));
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    return () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); };
  }, [onChange]);

  function addAt(day, e) {
    const r = e.currentTarget.getBoundingClientRect();
    let h = START + (e.clientY - r.top) / HOUR - MATCH_HOURS / 2;
    h = Math.max(START, Math.min(END - MATCH_HOURS, Math.round(h * 4) / 4));
    onChange([...slots, { id: newSlotId(), day, h, v: 1 }]);
  }

  const hours = [];
  for (let h = START; h < END; h++) hours.push(h);
  return (
    <div style={{ display: 'flex', border: '1px solid var(--line)', borderRadius: 12, overflow: 'hidden' }}>
      <div style={{ width: 56, flexShrink: 0, background: 'var(--bg)', borderRight: '1px solid var(--line)' }}>
        <div style={{ height: 52 }} />
        {hours.map((h) => (
          <div key={h} style={{ height: HOUR, fontSize: 11, color: 'var(--muted)', textAlign: 'right', paddingRight: 8 }}>{h}:00</div>
        ))}
      </div>
      <div ref={grid} style={{ flex: 1, display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))' }}>
        {DAY_NAMES.map((name, di) => (
          <div key={name} style={{ borderRight: di < 6 ? '1px solid var(--line-soft)' : 0 }}>
            <div style={{ height: 52, borderBottom: '1px solid var(--line)', display: 'flex', alignItems: 'center', padding: '0 10px', fontWeight: 600, fontSize: 14 }}>{name}</div>
            <div
              role="button"
              tabIndex={0}
              aria-label={`${name}: kliknij, żeby dodać mecz`}
              onClick={(e) => { if (e.target === e.currentTarget) addAt(di, e); }}
              onKeyDown={(e) => { if (e.key === 'Enter') onChange([...slots, { id: newSlotId(), day: di, h: 18, v: 1 }]); }}
              style={{
                position: 'relative', height: (END - START) * HOUR, cursor: 'copy',
                backgroundImage: `repeating-linear-gradient(to bottom, transparent 0, transparent ${HOUR - 1}px, #F4EFED ${HOUR - 1}px, #F4EFED ${HOUR}px)`
              }}
            >
              {slots.filter((s) => s.day === di).map((s) => {
                const L = LEVELS[s.v];
                return (
                  <button
                    key={s.id}
                    type="button"
                    title="Klik: zmień atrakcyjność. Przeciągnij: przesuń. Delete: usuń."
                    onPointerDown={(e) => { e.preventDefault(); e.currentTarget.focus(); drag.current = { id: s.id, x0: e.clientX, y0: e.clientY, h0: s.h, day0: s.day, moved: false }; }}
                    onKeyDown={(e) => {
                      if (e.key === 'Delete' || e.key === 'Backspace') onChange(slots.filter((x) => x.id !== s.id));
                      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onChange(slots.map((x) => (x.id === s.id ? { ...x, v: (x.v + 1) % 4 } : x))); }
                    }}
                    style={{
                      position: 'absolute', left: 6, right: 6, top: (s.h - START) * HOUR + 2, height: MATCH_HOURS * HOUR - 4,
                      borderRadius: 8, padding: 8, background: L.bg, color: L.fg, border: L.border, cursor: 'grab',
                      display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 4, touchAction: 'none', userSelect: 'none', textAlign: 'left'
                    }}
                  >
                    <span style={{ fontWeight: 700, fontSize: 15 }}>{shortTime(s.h)}–{shortTime(s.h + MATCH_HOURS)}</span>
                    <span style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em' }}>{L.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
