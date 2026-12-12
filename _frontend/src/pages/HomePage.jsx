import { useEffect, useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import { IconArrow, IconPlus } from '../components/Icons.jsx';
import { api } from '../api/index.js';
import { COMPETITIONS, useAppState } from '../state/AppState.jsx';
import { navigate } from '../state/router.js';
import { formatDate } from '../utils/calendar.js';

const tileStyle = {
  background: '#fff', border: '1px solid var(--line)', borderRadius: 16, padding: 24, display: 'flex',
  flexDirection: 'column', gap: 14, textAlign: 'left', transition: 'box-shadow .15s, transform .15s', minHeight: 180
};

export default function HomePage() {
  const { resetPlanner } = useAppState();
  const [plans, setPlans] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.listPlans().then(setPlans).catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <TopBar active="home" />
      <main className="container page" style={{ paddingTop: 48 }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <span style={{ fontSize: 13, fontWeight: 600, letterSpacing: '0.12em', textTransform: 'uppercase', color: 'var(--red-text)' }}>Sezon 2026/27</span>
          <h1 style={{ fontSize: 42, lineHeight: 1.1 }}>Terminarze rozgrywek</h1>
          <p style={{ margin: 0, fontSize: 16, color: 'var(--muted)' }}>Zaplanuj nowy terminarz albo otwórz zapisany plan.</p>
        </div>

        <div className="home-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 20 }}>
          <button
            type="button"
            className="tile-cta"
            onClick={() => { resetPlanner(); navigate('/plan'); }}
            style={{ gridRow: 'span 2', background: 'var(--bordo)', border: 0, borderRadius: 16, padding: 32, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 24, minHeight: 380, color: '#fff', position: 'relative', overflow: 'hidden', textAlign: 'left' }}
          >
            <span aria-hidden="true" style={{ position: 'absolute', right: -60, top: -60, width: 240, height: 240, borderRadius: '50%', border: '28px solid rgba(201,162,39,0.25)' }} />
            <span style={{ width: 64, height: 64, borderRadius: 16, background: 'var(--gold)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <IconPlus size={30} color="#3A0A12" />
            </span>
            <span style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <span style={{ fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 30, lineHeight: 1.15 }}>Zaplanuj nowy terminarz</span>
              <span style={{ fontSize: 15, lineHeight: 1.5, color: '#F7E7EA' }}>Wybierz rozgrywki, wgraj drużyny i sędziów, ustaw terminy i przerwy – resztę ułoży algorytm.</span>
              <span style={{ marginTop: 8, display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 600, fontSize: 15, color: 'var(--gold-light)' }}>Rozpocznij <IconArrow /></span>
            </span>
          </button>

          {error && <div className="error-box">{error}</div>}
          {plans === null && !error && <div className="card muted">Wczytuję zapisane plany…</div>}
          {plans?.map((p) => {
            const comp = COMPETITIONS.find((c) => c.id === p.competition);
            return (
              <button key={p.id} type="button" className="tile" style={tileStyle} onClick={() => navigate(`/plan-view/${p.id}`)}>
                <span style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="chip" style={{ color: 'var(--green)', background: 'var(--green-bg)' }}>Zapisany plan</span>
                  <span style={{ fontSize: 12, color: 'var(--muted)' }}>{comp?.season || ''}</span>
                </span>
                <span style={{ fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 22, lineHeight: 1.2 }}>{p.name}</span>
                <span style={{ fontSize: 14, color: 'var(--muted)' }}>
                  {[p.summary?.teams && `${p.summary.teams} drużyn`, p.summary?.rounds && `${p.summary.rounds} kolejek`].filter(Boolean).join(', ')}
                  {p.season ? `, ${formatDate(p.season.start)} – ${formatDate(p.season.end)}` : ''}
                </span>
                <span style={{ fontSize: 13, color: 'var(--muted)' }}>Zapisano {new Date(p.created_at).toLocaleDateString('pl-PL')}</span>
              </button>
            );
          })}
          <div style={{ ...tileStyle, background: 'var(--bg)', borderStyle: 'dashed' }}>
            <span className="chip" style={{ alignSelf: 'flex-start', color: 'var(--gold-text)', background: '#FBF1D3' }}>Wkrótce</span>
            <span style={{ fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 22, lineHeight: 1.2 }}>STS Puchar Polski</span>
            <span style={{ fontSize: 14, color: 'var(--muted)' }}>Terminy rund pucharowych w środku tygodnia.</span>
          </div>
        </div>
      </main>
    </>
  );
}
