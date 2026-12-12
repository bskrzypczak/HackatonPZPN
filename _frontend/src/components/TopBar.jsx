import Logo from './Logo.jsx';
import { navigate } from '../state/router.js';

export const COMPETITIONS_NAV = [
  { id: 'home', label: 'Strona główna' },
  { id: 'ekstraklasa', label: 'PKO BP Ekstraklasa' },
  { id: 'puchar', label: 'STS Puchar Polski' },
  { id: '1liga', label: 'Betclic 1. Liga' },
  { id: '2liga', label: 'Betclic 2. Liga' },
  { id: 'nizsze', label: 'Niższe ligi' }
];

export default function TopBar({ active = 'home' }) {
  return (
    <header className="no-print" style={{ background: 'var(--bordo)', borderBottom: '4px solid var(--gold)' }}>
      <div className="container" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 16, minHeight: 96 }}>
        <a href="#/" onClick={(e) => { e.preventDefault(); navigate('/'); }} style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <Logo size={60} />
          <span style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 20, color: '#fff' }}>Planowanie terminarza</span>
            <span style={{ fontSize: 12, color: 'var(--gold-light)' }}>Polski Związek Piłki Nożnej</span>
          </span>
        </a>
        <nav aria-label="Rozgrywki" style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
          {COMPETITIONS_NAV.map((t) => {
            const on = t.id === active;
            return (
              <a
                key={t.id}
                href={t.id === 'home' ? '#/' : '#'}
                aria-current={on ? 'page' : undefined}
                onClick={(e) => { e.preventDefault(); if (t.id === 'home') navigate('/'); }}
                style={{
                  padding: '12px 14px', borderRadius: 6, fontSize: 14, fontWeight: on ? 600 : 500,
                  color: on ? '#fff' : '#F7ECEE', boxShadow: on ? 'inset 0 -3px 0 var(--gold)' : 'none'
                }}
              >
                {t.label}
              </a>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
