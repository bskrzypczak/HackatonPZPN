import { useEffect, useState } from 'react';
import { IconBall } from './Icons.jsx';

export const STAGE_LABELS = [
  { id: 'calendar', label: 'Kalendarz' },
  { id: 'pairs', label: 'Pary i gospodarze' },
  { id: 'slots', label: 'Godziny' },
  { id: 'referees', label: 'Sędziowie' }
];

/** Pełnoekranowe oczekiwanie: etap, postęp, najlepszy wynik i ciekawostka co 8 s. */
export default function LoadingOverlay({ title = 'Układamy terminarz', subtitle, job, facts, error, onCancel, onBack }) {
  const [f, setF] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setF((x) => (x + 1) % Math.max(1, facts.length)), 8000);
    return () => clearInterval(t);
  }, [facts.length]);
  const stageIdx = Math.max(0, STAGE_LABELS.findIndex((s) => s.id === job?.stage));
  const pct = Math.round((job?.progress ?? 0.03) * 100);

  return (
    <div role="status" aria-live="polite" style={{ position: 'fixed', inset: 0, zIndex: 60, background: 'radial-gradient(circle at 50% 35%, #8E1A2C 0%, #5C0E1A 70%)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 32, overflow: 'auto' }}>
      <div style={{ width: '100%', maxWidth: 760, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 32, textAlign: 'center' }}>
        <div style={{ position: 'relative', width: 132, height: 132 }}>
          {!error && <div style={{ position: 'absolute', inset: 0, borderRadius: '50%', border: '6px solid rgba(255,255,255,0.15)', borderTopColor: 'var(--gold)', animation: 'spin 1.6s linear infinite' }} />}
          <div style={{ position: 'absolute', inset: 22, borderRadius: '50%', background: 'rgba(255,255,255,0.08)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--gold-light)' }}>
            <IconBall />
          </div>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h1 style={{ fontSize: 36, lineHeight: 1.15 }}>{error ? 'Nie udało się ułożyć terminarza' : title}</h1>
          {subtitle && <p style={{ margin: 0, fontSize: 16, color: '#F3DDE1' }}>{subtitle}</p>}
        </div>

        {error ? (
          <div style={{ width: '100%', background: 'rgba(255,255,255,0.08)', border: '1px solid rgba(255,255,255,0.3)', borderRadius: 18, padding: '24px 28px', textAlign: 'left', display: 'flex', flexDirection: 'column', gap: 12 }}>
            <span style={{ fontSize: 17, fontWeight: 600 }}>{error.message}</span>
            {error.errors?.length > 0 && <ul style={{ margin: 0, paddingLeft: 20, color: '#F7E7EA' }}>{error.errors.map((e, i) => <li key={i}>{e.file ? `${e.file}: ` : ''}{e.message}</li>)}</ul>}
            <div><button type="button" className="btn" onClick={onBack}>Wróć do ustawień</button></div>
          </div>
        ) : (
          <>
            <div style={{ width: '100%', maxWidth: 560, display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ height: 8, borderRadius: 8, background: 'rgba(255,255,255,0.15)', overflow: 'hidden' }}>
                <div style={{ height: 8, width: `${pct}%`, background: 'var(--gold)', borderRadius: 8, transition: 'width .8s ease' }} />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 8 }}>
                {STAGE_LABELS.map((s, i) => {
                  const done = i < stageIdx || job?.status === 'done';
                  const now = i === stageIdx && job?.status !== 'done';
                  return (
                    <div key={s.id} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6, fontSize: 13, color: done || now ? '#fff' : '#E7C9CF' }}>
                      <span style={{ width: 28, height: 28, borderRadius: '50%', border: `2px solid ${done || now ? 'var(--gold)' : 'rgba(255,255,255,0.35)'}`, background: done ? 'var(--gold)' : 'transparent', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 13, fontWeight: 700, color: '#3A0A12' }}>{done ? '✓' : ''}</span>
                      {s.label}
                    </div>
                  );
                })}
              </div>
              {job?.best?.breaks != null && <span style={{ fontSize: 14, color: '#F3DDE1' }}>Najlepszy dotąd wynik: {job.best.breaks} przerw</span>}
            </div>

            <div style={{ width: '100%', background: 'rgba(255,255,255,0.08)', border: '1px solid rgba(201,162,39,0.45)', borderRadius: 18, padding: '28px 32px', display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'center' }}>
              <span style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.14em', textTransform: 'uppercase', color: '#E5C46B' }}>Czy wiesz, że…</span>
              <p key={f} style={{ margin: 0, fontSize: 22, lineHeight: 1.45, fontWeight: 500, minHeight: 96, display: 'flex', alignItems: 'center', justifyContent: 'center', animation: 'fade-in .5s ease' }}>{facts[f]}</p>
              <div style={{ display: 'flex', gap: 8 }}>
                {facts.map((_, i) => <span key={i} style={{ width: 8, height: 8, borderRadius: '50%', background: i === f ? 'var(--gold)' : 'rgba(255,255,255,0.3)' }} />)}
              </div>
            </div>
            {onCancel && <button type="button" onClick={onCancel} style={{ background: 'transparent', border: 0, color: 'var(--gold-light)', fontSize: 14, fontWeight: 600 }}>Anuluj generowanie</button>}
          </>
        )}
      </div>
    </div>
  );
}
