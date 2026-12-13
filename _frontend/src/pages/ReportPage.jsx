import { useMemo, useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import Crest from '../components/Crest.jsx';
import { COMPETITIONS, useAppState } from '../state/AppState.jsx';
import { navigate } from '../state/router.js';
import { buildReport } from '../utils/report.js';
import { exportTransportRequestsCsv } from '../utils/export.js';

const fmt = (n, d = 0) => (n == null ? '–' : n.toLocaleString('pl-PL', { maximumFractionDigits: d, minimumFractionDigits: d }));

export default function ReportPage() {
  const { reportResult: result } = useAppState();
  const report = useMemo(() => (result ? buildReport(result) : null), [result]);

  if (!report) {
    return (
      <><TopBar /><main className="container page">
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'flex-start' }}>
          <span>Raport powstaje z gotowego terminarza. Otwórz terminarz i kliknij „Generuj raport”.</span>
          <button type="button" className="btn btn-primary" onClick={() => navigate('/')}>Strona główna</button>
        </div>
      </main></>
    );
  }
  const comp = COMPETITIONS.find((c) => c.id === result.payload?.competition);
  const title = result.planName || `${comp?.name || 'Terminarz'} ${comp?.season || ''}`.trim();
  const s = report.summary;
  const hasTransportRequests = Array.isArray(result.reports?.transport_requests);

  return (
    <>
      <TopBar active={result.payload?.competition || 'ekstraklasa'} />
      <main className="container page report">
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-end', gap: 16 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <button type="button" className="no-print" onClick={() => window.history.back()} style={{ alignSelf: 'flex-start', border: 0, background: 'none', padding: 0, fontSize: 13, color: 'var(--red-text)', fontWeight: 600 }}>← Wróć do terminarza</button>
            <span style={{ fontSize: 13, fontWeight: 600, letterSpacing: '0.12em', textTransform: 'uppercase', color: 'var(--red-text)' }}>Raport planu</span>
            <h1 style={{ fontSize: 38, lineHeight: 1.1 }}>{title}</h1>
            <span style={{ fontSize: 14, color: 'var(--muted)' }}>{s.teams} drużyn, {report.rounds} kolejek, {s.matches} meczów. Wygenerowano {new Date().toLocaleDateString('pl-PL')}.</span>
          </div>
          <div className="no-print" style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            <span title={hasTransportRequests ? undefined : 'Wygeneruj plan ponownie'}>
              <button type="button" className="btn btn-outline" disabled={!hasTransportRequests}
                onClick={() => exportTransportRequestsCsv(result, title)}>
                Pobierz prośby transportowe (CSV)
              </button>
            </span>
            <button type="button" className="btn btn-primary" onClick={() => window.print()}>Pobierz raport (PDF)</button>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 16 }}>
          <Tile label="Przerwy w sezonie" value={fmt(s.breaks)} note={s.minBreaks != null ? (s.breaks === s.minBreaks ? `teoretyczne minimum (${s.minBreaks})` : `minimum teoretyczne ${s.minBreaks}`) : 'dwa mecze z rzędu u siebie lub na wyjeździe'} />
          {s.hitsTotal != null && <Tile label="Hity w sezonie" value={fmt(s.hitsTotal)} note={`średnio ${fmt(s.hitsAvg, 1)} na kolejkę`} />}
          {s.kmTotal != null && <Tile label="Podróże klubów" value={`${fmt(s.kmTotal)} km`} note={`średnio ${fmt(s.kmTotal / s.teams)} km na drużynę`} />}
          {s.refKmTotal != null && <Tile label="Podróże sędziów" value={`${fmt(s.refKmTotal)} km`} note={`średnio ${fmt(s.refKmTotal / s.matches)} km na mecz`} />}
        </div>

        {report.hits && (
          <section className="card report-section">
            <h2 style={{ fontSize: 20 }}>Hity na kolejkę</h2>
            <p className="hint" style={{ margin: '6px 0 16px' }}>Hit to mecz z atrakcyjnością co najmniej {fmt(report.threshold)} na 100. Równe słupki znaczą, że hity są rozłożone na cały sezon, a nie skupione w kilku kolejkach.</p>
            <HitsChart hits={report.hits} avg={s.hitsAvg} />
          </section>
        )}

        <section className="card report-section">
          <h2 style={{ fontSize: 20 }}>Drużyny</h2>
          <p className="hint" style={{ margin: '6px 0 16px' }}>Wzór sezonu: <Legend /> Złota ramka oznacza przerwę. {report.teams.some((t) => t.km != null) && 'Kilometry to podróże na mecze wyjazdowe w obie strony, w linii prostej między stadionami.'}</p>
          <TeamsTable teams={report.teams} />
        </section>

        {report.referees && (
          <section className="card report-section">
            <h2 style={{ fontSize: 20 }}>Sędziowie</h2>
            <p className="hint" style={{ margin: '6px 0 16px' }}>Kilometry: z domu sędziego na stadion gospodarza i z powrotem.</p>
            <RefereesTable referees={report.referees} />
          </section>
        )}
      </main>
    </>
  );
}

function Tile({ label, value, note }) {
  return (
    <div className="card" style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 6 }}>
      <span style={{ fontSize: 13, color: 'var(--muted)', fontWeight: 600 }}>{label}</span>
      <span style={{ fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 30, lineHeight: 1.1 }}>{value}</span>
      <span style={{ fontSize: 13, color: 'var(--muted)' }}>{note}</span>
    </div>
  );
}

function HitsChart({ hits, avg }) {
  const [hover, setHover] = useState(null);
  const W = 1000, H = 240, padL = 32, padR = 84, padB = 28, padT = 16;
  const max = Math.max(2, ...hits.map((h) => h.hits));
  const step = (W - padL - padR) / hits.length;
  const bw = Math.max(4, step - 2); // 2 px odstępu między słupkami
  const y = (v) => padT + (H - padT - padB) * (1 - v / max);
  const ticks = Array.from({ length: max + 1 }, (_, i) => i);
  return (
    <div style={{ position: 'relative' }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Liczba hitów w każdej kolejce" style={{ display: 'block' }}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={padL} x2={W - padR} y1={y(t)} y2={y(t)} stroke="#EFE9E7" strokeWidth="1" />
            <text x={padL - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#5E5859">{t}</text>
          </g>
        ))}
        {hits.map((h, i) => {
          const x = padL + i * step + 1;
          const top = y(h.hits), base = y(0);
          const r = Math.min(4, (base - top) / 2, bw / 2);
          return (
            <g key={h.round} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
              <rect x={padL + i * step} y={padT} width={step} height={H - padT - padB} fill="transparent" />
              {h.hits > 0 && (
                <path d={`M${x},${base} V${top + r} Q${x},${top} ${x + r},${top} H${x + bw - r} Q${x + bw},${top} ${x + bw},${top + r} V${base} Z`}
                  fill={hover === i ? '#5C0E1A' : '#7A1424'} />
              )}
              {(i === 0 || (i + 1) % 5 === 0) && <text x={x + bw / 2} y={H - 8} textAnchor="middle" fontSize="11" fill="#5E5859">{h.round}</text>}
            </g>
          );
        })}
        {avg != null && (
          <g>
            <line x1={padL} x2={W - padR} y1={y(avg)} y2={y(avg)} stroke="#B8912F" strokeWidth="2" strokeDasharray="6 4" />
            <text x={W - padR + 8} y={y(avg) + 4} textAnchor="start" fontSize="12" fontWeight="600" fill="#1D1B1C">średnio {fmt(avg, 1)}</text>
          </g>
        )}
        <line x1={padL} x2={W - padR} y1={y(0)} y2={y(0)} stroke="#CFC6C3" strokeWidth="1" />
      </svg>
      {hover != null && (
        <div className="no-print" style={{ position: 'absolute', left: `${((padL + hover * step + step / 2) / W) * 100}%`, top: 0, transform: 'translateX(-50%)', background: '#1D1B1C', color: '#fff', fontSize: 12, padding: '6px 10px', borderRadius: 8, pointerEvents: 'none', whiteSpace: 'nowrap' }}>
          {hits[hover].round}. kolejka: {hits[hover].hits} {hits[hover].hits === 1 ? 'hit' : 'hity'}
        </div>
      )}
    </div>
  );
}

function Legend() {
  return (
    <span style={{ display: 'inline-flex', gap: 10, alignItems: 'center', marginRight: 6 }}>
      <Cell v="H" /> u siebie <Cell v="A" /> wyjazd <Cell v="-" /> pauza.
    </span>
  );
}

function Cell({ v, brk }) {
  const bg = v === 'H' ? '#7A1424' : v === 'A' ? '#E9DFDD' : '#FFFFFF';
  return <span className="pcell" style={{ display: 'inline-block', width: 10, height: 18, borderRadius: 2, background: bg, boxShadow: brk ? '0 0 0 2px #C9A227' : 'inset 0 0 0 1px #D9D1CF', verticalAlign: 'middle' }} />;
}

function useSort(rows, initial) {
  const [sort, setSort] = useState(initial);
  const sorted = useMemo(() => {
    const out = [...rows];
    out.sort((a, b) => {
      const x = a[sort.key], y = b[sort.key];
      if (typeof x === 'string') return sort.dir * x.localeCompare(y, 'pl');
      return sort.dir * ((x ?? -1) - (y ?? -1));
    });
    return out;
  }, [rows, sort]);
  const th = (key, label, align = 'left', width, cls) => (
    <th scope="col" className={cls} style={{ width, textAlign: align }} aria-sort={sort.key === key ? (sort.dir > 0 ? 'ascending' : 'descending') : 'none'}>
      <button type="button" className="th-btn" style={{ justifyContent: align === 'right' ? 'flex-end' : 'flex-start' }}
        onClick={() => setSort({ key, dir: sort.key === key ? -sort.dir : (typeof rows[0]?.[key] === 'string' ? 1 : -1) })}>
        {label}{sort.key === key ? (sort.dir > 0 ? ' ↑' : ' ↓') : ''}
      </button>
    </th>
  );
  return [sorted, th];
}

function TeamsTable({ teams }) {
  const [rows, th] = useSort(teams, { key: 'team', dir: 1 });
  const hasKm = teams.some((t) => t.km != null);
  return (
    <div style={{ overflowX: 'auto' }}>
      <table className="rtable">
        <thead><tr>
          {th('team', 'Drużyna', 'left', '24%')}
          <th scope="col" style={{ width: '46%' }}>Wzór sezonu</th>
          {th('breaks', 'Przerwy', 'right', '10%')}
          {th('away', 'Wyjazdy', 'right', '10%', 'no-print')}
          {hasKm && th('km', 'Kilometry', 'right', '10%')}
        </tr></thead>
        <tbody>
          {rows.map((t) => (
            <tr key={t.team}>
              <th scope="row"><span className="tname" style={{ display: 'flex', alignItems: 'center', gap: 10 }}><Crest team={t.team} size={26} />{t.team}</span></th>
              <td><span style={{ display: 'flex', gap: 2, flexWrap: 'nowrap' }}>{[...t.pattern].map((v, i) => <Cell key={i} v={v} brk={i > 0 && v !== '-' && v === t.pattern[i - 1]} />)}</span></td>
              <td style={{ textAlign: 'right' }}>{t.breaks}</td>
              <td className="no-print" style={{ textAlign: 'right' }}>{t.away}</td>
              {hasKm && <td style={{ textAlign: 'right' }}>{fmt(t.km)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RefereesTable({ referees }) {
  const data = referees.map((r) => ({ ...r, perMatch: r.travel_km != null && r.matches ? Math.round(r.travel_km / r.matches) : null }));
  const [rows, th] = useSort(data, { key: 'matches', dir: -1 });
  return (
    <div style={{ overflowX: 'auto' }}>
      <table className="rtable">
        <thead><tr>
          {th('name', 'Sędzia', 'left', '24%')}
          {th('city', 'Miasto', 'left', '20%')}
          {th('matches', 'Mecze', 'right', '12%')}
          {th('longestStreak', 'Najdłuższa seria', 'right', '18%')}
          {th('travel_km', 'Kilometry', 'right', '13%')}
          {th('perMatch', 'Km na mecz', 'right', '13%')}
        </tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <th scope="row">{r.name}</th>
              <td>{r.city}</td>
              <td style={{ textAlign: 'right' }}>{r.matches}</td>
              <td style={{ textAlign: 'right' }}>{r.longestStreak}</td>
              <td style={{ textAlign: 'right' }}>{fmt(r.travel_km)}</td>
              <td style={{ textAlign: 'right' }}>{fmt(r.perMatch)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
