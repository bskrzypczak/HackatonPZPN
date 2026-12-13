import { useEffect, useMemo, useRef, useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import Crest from '../components/Crest.jsx';
import Modal from '../components/Modal.jsx';
import LoadingOverlay from '../components/LoadingOverlay.jsx';
import { IconCheck, IconRefresh } from '../components/Icons.jsx';
import { api, isMock } from '../api/index.js';
import { COMPETITIONS, useAppState } from '../state/AppState.jsx';
import { useGenerator } from '../state/useGenerator.js';
import { navigate } from '../state/router.js';
import { formatDate, formatDayLong, MONTH_GEN, parseIso, WEEKDAY_NAMES, WEEKDAY_SHORT, weekdayIndex } from '../utils/calendar.js';
import { timeToHours } from '../utils/timeslots.js';
import { exportCsv, exportIcal, exportJson, exportPdf, exportTransportRequestsCsv } from '../utils/export.js';

const HOUR = 44;
const HIT = 70; // próg „hitu” – jak domyślny próg atrakcyjności w backendzie

export default function ResultPage({ planId }) {
  const { result: current } = useAppState();
  const [loaded, setLoaded] = useState(null);
  const [loadError, setLoadError] = useState(null);

  useEffect(() => {
    if (!planId) return;
    setLoaded(null); setLoadError(null);
    api.getPlan(planId).then((p) => setLoaded({ ...p.result, payload: p.payload, planName: p.name })).catch((e) => setLoadError(e.message));
  }, [planId]);

  const result = planId ? loaded : current;
  if (planId && loadError) return <Shell><div className="error-box">{loadError}</div></Shell>;
  if (!result) {
    return (
      <Shell>
        {planId ? <div className="card muted">Wczytuję plan…</div> : (
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'flex-start' }}>
            <span>Nie ma jeszcze wygenerowanego terminarza.</span>
            <button type="button" className="btn btn-primary" onClick={() => navigate('/plan')}>Zaplanuj terminarz</button>
          </div>
        )}
      </Shell>
    );
  }
  return <ResultView result={result} />;
}

function Shell({ children }) {
  return (<><TopBar /><main className="container page">{children}</main></>);
}

function ResultView({ result }) {
  const gen = useGenerator();
  const { setReportResult } = useAppState();
  const payload = result.payload || {};
  const comp = COMPETITIONS.find((c) => c.id === payload.competition);
  const title = result.planName || `${comp?.name || 'Terminarz'} ${comp?.season || ''}`.trim();
  const rounds = useMemo(() => {
    const by = {};
    result.matches.forEach((m, i) => { (by[m.round] = by[m.round] || []).push({ ...m, _i: i }); });
    // w kolejce: od piątku do poniedziałku, potem godzina (a bez dat – kolejność z backendu)
    const byTerm = (a, b) => String(a.date || '').localeCompare(String(b.date || '')) || String(a.time || '').localeCompare(String(b.time || '')) || a._i - b._i;
    return Object.keys(by).map(Number).sort((a, b) => a - b).map((r) => ({ round: r, matches: by[r].sort(byTerm) }));
  }, [result]);
  const [view, setView] = useState('cal');
  const [ri, setRi] = useState(0);
  const [sel, setSel] = useState(null);       // { match } albo { date }
  const [fromRound, setFromRound] = useState(() => Math.min(rounds.length, Math.ceil(rounds.length / 2) + 1));
  const [saveOpen, setSaveOpen] = useState(false);
  const dates = result.matches.map((m) => m.date).filter(Boolean).sort();
  const round = rounds[Math.min(ri, rounds.length - 1)];

  useEffect(() => { setSel(round?.matches[0] ? { match: round.matches[0] } : null); }, [ri, result]); // eslint-disable-line react-hooks/exhaustive-deps

  const regenerate = () => gen.start({ ...payload, options: {} });
  const regenerateFrom = () => gen.start({ ...payload, options: { from_round: Number(fromRound), previous_schedule: result.matches } });

  return (
    <>
      <TopBar active={payload.competition || 'ekstraklasa'} />
      <main className="container page" style={{ gap: 22 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-end', gap: 16 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--green)', display: 'flex', alignItems: 'center', gap: 6 }}>
              <IconCheck color="var(--green)" />{result.summary?.changed_matches != null ? `Terminarz przeliczony, zmienione mecze: ${result.summary.changed_matches}` : 'Terminarz gotowy, wszystkie warunki spełnione'}
            </span>
            <h1 style={{ fontSize: 38, lineHeight: 1.1 }}>{title}</h1>
            <span style={{ fontSize: 14, color: 'var(--muted)' }}>
              {[`${rounds.length} kolejek`, `${result.matches.length} meczów`, result.summary?.breaks != null && `${result.summary.breaks} przerw`, dates.length && `${formatDate(dates[0])} – ${formatDate(dates[dates.length - 1])}`].filter(Boolean).join(', ')}
            </span>
          </div>
          <div className="no-print" style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
            <button type="button" className="btn btn-sm" onClick={regenerate}><IconRefresh color="#7A1424" />Generuj ponownie</button>
            <div style={{ height: 40, display: 'inline-flex', alignItems: 'center', border: '1px solid #D9D1CF', borderRadius: 10, background: '#fff', overflow: 'hidden' }}>
              <label htmlFor="from" style={{ padding: '0 10px 0 14px', fontSize: 14, fontWeight: 600 }}>Od kolejki</label>
              <select id="from" value={fromRound} onChange={(e) => setFromRound(e.target.value)} style={{ height: 40, border: 0, borderLeft: '1px solid #EEE8E6', padding: '0 8px', fontSize: 14, background: '#fff' }}>
                {rounds.slice(1).map((r) => <option key={r.round} value={r.round}>{r.round}</option>)}
              </select>
              <button type="button" onClick={regenerateFrom} style={{ height: 40, border: 0, padding: '0 14px', background: '#F6EFEC', fontSize: 14, fontWeight: 600, color: 'var(--bordo)' }}>Generuj</button>
            </div>
            <button type="button" className="btn btn-sm btn-outline" onClick={() => { setReportResult({ ...result, planName: title }); navigate('/report'); }}>Generuj raport</button>
            <ExportMenu result={result} name={title} />
            <button type="button" className="btn btn-sm btn-primary" onClick={() => setSaveOpen(true)}>Zapisz plan</button>
          </div>
        </div>

        {result.warnings?.length > 0 && (
          <div className="card" style={{ background: '#FFF8E6', borderColor: '#F0D58A', padding: '14px 20px', fontSize: 14 }}>
            {result.warnings.map((w, i) => <div key={i}>{w}</div>)}
          </div>
        )}

        <div className="no-print" style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
          <div className="segmented" role="group" aria-label="Widok">
            <button type="button" aria-pressed={view === 'cal'} onClick={() => setView('cal')}>Kalendarz</button>
            <button type="button" aria-pressed={view === 'list'} onClick={() => setView('list')}>Lista</button>
          </div>
          {view === 'cal' && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <button type="button" className="icon-btn" aria-label="Poprzednia kolejka" disabled={ri === 0} onClick={() => setRi(ri - 1)}>‹</button>
              <select aria-label="Kolejka" value={ri} onChange={(e) => setRi(Number(e.target.value))} style={{ height: 44, border: '1px solid var(--line)', borderRadius: 10, padding: '0 10px', fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 17, background: '#fff', minWidth: 300 }}>
                {rounds.map((r, i) => <option key={r.round} value={i}>{r.round}. kolejka{roundDates(r) ? `, ${roundDates(r)}` : ''}</option>)}
              </select>
              <button type="button" className="icon-btn" aria-label="Następna kolejka" disabled={ri >= rounds.length - 1} onClick={() => setRi(ri + 1)}>›</button>
            </div>
          )}
        </div>

        {view === 'cal' && round && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 20, alignItems: 'flex-start' }}>
            <RoundCalendar round={round} sel={sel} onSelect={setSel} />
            <DetailPanel sel={sel} round={round} onSelect={setSel} />
          </div>
        )}
        {view === 'list' && <ScheduleList rounds={rounds} />}
      </main>

      {saveOpen && <SaveDialog result={result} payload={payload} defaultName={title} onClose={() => setSaveOpen(false)} />}
      {gen.running && (
        <LoadingOverlay title="Przeliczamy terminarz" subtitle={`${title}${isMock ? ' (tryb demo, bez backendu)' : ''}`}
          job={gen.job} facts={gen.facts} error={gen.error} onCancel={gen.cancel} onBack={gen.dismiss} />
      )}
    </>
  );
}

function roundDates(r) {
  const ds = r.matches.map((m) => m.date).filter(Boolean).sort();
  if (!ds.length) return '';
  const a = parseIso(ds[0]), b = parseIso(ds[ds.length - 1]);
  if (ds[0] === ds[ds.length - 1]) return `${a.getDate()} ${MONTH_GEN[a.getMonth()]} ${a.getFullYear()}`;
  if (a.getMonth() === b.getMonth()) return `${a.getDate()}–${b.getDate()} ${MONTH_GEN[a.getMonth()]} ${a.getFullYear()}`;
  return `${a.getDate()} ${MONTH_GEN[a.getMonth()]} – ${b.getDate()} ${MONTH_GEN[b.getMonth()]} ${b.getFullYear()}`;
}

/** Mecze o tej samej godzinie (np. ostatnia kolejka grana równocześnie) – jeden blok zamiast nakładających się. */
function sharedGroups(matches) {
  const groups = {};
  matches.forEach((m) => { (groups[m.time] = groups[m.time] || []).push(m); });
  return Object.values(groups);
}

function RoundCalendar({ round, sel, onSelect }) {
  const days = [...new Set(round.matches.map((m) => m.date || ''))].sort();
  const timed = round.matches.filter((m) => m.time);
  if (!timed.length) {
    // tryb BASIC: bez dat i godzin – same pary kolejki
    return (
      <div style={{ flex: '999 1 640px', minWidth: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 12 }}>
        {round.matches.map((m) => (
          <button key={m._i} type="button" onClick={() => onSelect({ match: m })} className="card" style={{ padding: 16, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10, borderColor: sel?.match?._i === m._i ? 'var(--gold)' : 'var(--line)' }}>
            <Crest team={m.home} size={36} /><span className="muted" style={{ fontSize: 12 }}>vs</span><Crest team={m.away} size={36} />
          </button>
        ))}
      </div>
    );
  }
  const hs = timed.map((m) => timeToHours(m.time));
  const start = Math.max(0, Math.floor(Math.min(...hs)) - 1);
  const end = Math.min(24, Math.ceil(Math.max(...hs)) + 3);
  const hours = Array.from({ length: end - start }, (_, i) => start + i);
  return (
    <div style={{ flex: '999 1 640px', minWidth: 0, background: '#fff', border: '1px solid var(--line)', borderRadius: 16, overflow: 'hidden', display: 'flex' }}>
      <div style={{ width: 56, flexShrink: 0, background: 'var(--bg)', borderRight: '1px solid var(--line)' }}>
        <div style={{ height: 60 }} />
        {hours.map((h) => <div key={h} style={{ height: HOUR, fontSize: 11, color: 'var(--muted)', textAlign: 'right', paddingRight: 8 }}>{h}:00</div>)}
      </div>
      <div style={{ flex: 1, display: 'grid', gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` }}>
        {days.map((d, di) => {
          const daySel = sel?.date === d;
          return (
            <div key={d || di} style={{ borderRight: di < days.length - 1 ? '1px solid var(--line-soft)' : 0 }}>
              <button type="button" onClick={() => onSelect({ date: d })} style={{ width: '100%', height: 60, border: 0, borderBottom: '1px solid var(--line)', background: daySel ? '#FFF8E6' : '#fff', display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'flex-start', padding: '0 12px' }}>
                <span style={{ fontWeight: 700, fontSize: 14 }}>{d ? WEEKDAY_NAMES[weekdayIndex(d)] : 'Bez daty'}</span>
                {d && <span style={{ fontSize: 12, color: 'var(--muted)' }}>{formatDate(d).slice(0, 5)}</span>}
              </button>
              <div style={{ position: 'relative', height: hours.length * HOUR, backgroundImage: `repeating-linear-gradient(to bottom, transparent 0, transparent ${HOUR - 1}px, #F4EFED ${HOUR - 1}px, #F4EFED ${HOUR}px)` }}>
                {sharedGroups(round.matches.filter((m) => (m.date || '') === d && m.time)).map((g) => g.length > 1 ? (
                  <button key={`g${g[0]._i}`} type="button" className="match-block" onClick={() => onSelect({ date: d })} aria-label={`${g.length} meczów o ${g[0].time}`}
                    style={{ position: 'absolute', left: 6, right: 6, top: (timeToHours(g[0].time) - start) * HOUR + 2, height: 2 * HOUR - 4, borderRadius: 10, border: '2px solid var(--gold)', background: '#FFF8E6', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 4, padding: 4 }}>
                    <span style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 2, maxHeight: 44, overflow: 'hidden' }}>
                      {g.flatMap((m) => [m.home, m.away]).map((t, i) => <Crest key={i} team={t} size={18} />)}
                    </span>
                    <span style={{ fontSize: 12, fontWeight: 700, color: '#3A3536' }}>{g[0].time}, {g.length} meczów naraz</span>
                  </button>
                ) : g.map((m) => {
                  const on = sel?.match?._i === m._i;
                  const hit = (m.attractiveness ?? 0) >= HIT;
                  return (
                    <button key={m._i} type="button" className="match-block" onClick={() => onSelect({ match: m })} aria-label={`${m.home} – ${m.away}, ${m.time}`}
                      style={{ position: 'absolute', left: 6, right: 6, top: (timeToHours(m.time) - start) * HOUR + 2, height: 2 * HOUR - 4, borderRadius: 10, border: `2px solid ${on ? 'var(--gold)' : hit ? '#E5C46B' : '#EEE8E6'}`, background: on ? '#FFF8E6' : '#fff', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 6, padding: 4 }}>
                      <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <Crest team={m.home} size={34} /><span style={{ fontSize: 11, color: '#8A8183' }}>vs</span><Crest team={m.away} size={34} />
                      </span>
                      <span style={{ fontSize: 12, fontWeight: 700, color: '#3A3536' }}>{m.time}</span>
                    </button>
                  );
                }))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function DetailPanel({ sel, round, onSelect }) {
  if (sel?.date !== undefined && !sel?.match) {
    const ms = round.matches.filter((m) => (m.date || '') === sel.date);
    return (
      <aside style={{ flex: '1 1 320px', background: '#fff', border: '1px solid var(--line)', borderRadius: 16, overflow: 'hidden' }}>
        <div style={{ background: 'var(--bordo)', color: '#fff', padding: '18px 22px', borderBottom: '4px solid var(--gold)', fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 18 }}>{sel.date ? formatDayLong(sel.date) : 'Mecze bez daty'}</div>
        {ms.map((m) => (
          <button key={m._i} type="button" onClick={() => onSelect({ match: m })} style={{ width: '100%', border: 0, borderBottom: '1px solid var(--line-soft)', background: '#fff', padding: '14px 22px', display: 'grid', gridTemplateColumns: '48px 1fr', gap: 12, alignItems: 'center', textAlign: 'left' }}>
            <span style={{ fontWeight: 700 }}>{m.time || ''}</span>
            <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600, fontSize: 14, flexWrap: 'wrap' }}><Crest team={m.home} size={28} />{m.home} – {m.away}<Crest team={m.away} size={28} /></span>
          </button>
        ))}
      </aside>
    );
  }
  const m = sel?.match;
  if (!m) return <aside className="card muted" style={{ flex: '1 1 320px' }}>Kliknij mecz albo dzień w kalendarzu, żeby zobaczyć szczegóły.</aside>;
  const hit = (m.attractiveness ?? 0) >= HIT;
  return (
    <aside style={{ flex: '1 1 320px', background: '#fff', border: '1px solid var(--line)', borderRadius: 16, overflow: 'hidden' }}>
      <div style={{ background: 'var(--bordo)', color: '#fff', padding: 22, display: 'flex', flexDirection: 'column', gap: 16, borderBottom: '4px solid var(--gold)' }}>
        <span style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--gold-light)' }}>{m.round}. kolejka{m.date ? `, ${formatDayLong(m.date)}` : ''}</span>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr auto 1fr', alignItems: 'center', gap: 10, textAlign: 'center' }}>
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}><Crest team={m.home} size={64} /><span style={{ fontWeight: 700, fontSize: 15 }}>{m.home}</span></div>
          <span style={{ fontFamily: 'var(--font-head)', fontSize: 22, fontWeight: 700, color: 'var(--gold-light)' }}>{m.time || 'vs'}</span>
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}><Crest team={m.away} size={64} /><span style={{ fontWeight: 700, fontSize: 15 }}>{m.away}</span></div>
        </div>
      </div>
      <div style={{ padding: '18px 22px', display: 'flex', flexDirection: 'column', gap: 12, fontSize: 14 }}>
        {m.referee && <Detail label="Sędzia">{m.referee.name || m.referee.id}{m.referee.city ? ` (${m.referee.city})` : ''}</Detail>}
        {m.attractiveness != null && <Detail label="Atrakcyjność">{Math.round(m.attractiveness)}/100</Detail>}
        {m.slot_value != null && <Detail label="Termin">{m.slot_value === 0 ? 'Rezerwowy' : ['', 'Niski', 'Średni', 'Top'][m.slot_value]}</Detail>}
        {m.foreign_match_conflicts?.length > 0 && (
          <Detail label="Nakładanie z meczem zagranicznym">
            {m.foreign_match_conflicts.map((fixture) =>
              `${fixture.competition}: ${fixture.home} – ${fixture.away} (${fixture.time}${fixture.confirmed ? '' : ', godzina szacunkowa'})`
            ).join('; ')}
          </Detail>
        )}
        {hit && <span className="chip" style={{ alignSelf: 'flex-start', color: '#3A0A12', background: 'var(--gold-light)' }}>Hit kolejki</span>}
      </div>
    </aside>
  );
}

function Detail({ label, children }) {
  return <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}><span style={{ color: 'var(--muted)' }}>{label}</span><span style={{ fontWeight: 600, textAlign: 'right' }}>{children}</span></div>;
}

function ScheduleList({ rounds }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {rounds.map((r) => (
        <section key={r.round} style={{ background: '#fff', border: '1px solid var(--line)', borderRadius: 16, overflow: 'hidden', breakInside: 'avoid' }}>
          <div style={{ padding: '14px 20px', background: '#FAF3F1', borderBottom: '1px solid #EEE4E1', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
            <span style={{ fontFamily: 'var(--font-head)', fontWeight: 700, fontSize: 18 }}>{r.round}. kolejka</span>
            <span style={{ fontSize: 13, color: 'var(--muted)' }}>{roundDates(r)}</span>
          </div>
          {r.matches.map((m) => (
            <div key={m._i} className="list-row" style={{ display: 'grid', gridTemplateColumns: '150px 1fr 24px 1fr 220px', alignItems: 'center', gap: 12, padding: '12px 20px', borderBottom: '1px solid #F4EFED' }}>
              <span style={{ fontSize: 13, color: 'var(--muted)' }}>{m.date ? `${WEEKDAY_SHORT[weekdayIndex(m.date)]} ${formatDate(m.date).slice(0, 5)}${m.time ? `, ${m.time}` : ''}` : ''}</span>
              <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 10, fontWeight: 600, fontSize: 15, textAlign: 'right' }}>{m.home}<Crest team={m.home} size={32} /></span>
              <span style={{ textAlign: 'center', fontSize: 12, color: '#8A8183' }}>–</span>
              <span style={{ display: 'flex', alignItems: 'center', gap: 10, fontWeight: 600, fontSize: 15 }}><Crest team={m.away} size={32} />{m.away}</span>
              <span style={{ fontSize: 12, color: 'var(--muted)', textAlign: 'right' }}>{m.referee ? `Sędzia: ${m.referee.name || m.referee.id}` : ''}</span>
            </div>
          ))}
        </section>
      ))}
    </div>
  );
}

function ExportMenu({ result, name }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (!ref.current?.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [open]);
  const item = (label, fn) => (
    <button type="button" onClick={() => { setOpen(false); fn(); }} style={{ textAlign: 'left', padding: '10px 12px', border: 0, background: '#fff', borderRadius: 8, fontSize: 14 }}>{label}</button>
  );
  const transportItem = Array.isArray(result.reports?.transport_requests)
    ? item('Prośby transportowe (CSV)', () => exportTransportRequestsCsv(result, name))
    : (
      <span key="transport-requests" title="Wygeneruj plan ponownie">
        <button type="button" disabled style={{ width: '100%', textAlign: 'left', padding: '10px 12px', border: 0, background: '#fff', borderRadius: 8, fontSize: 14 }}>
          Prośby transportowe (CSV)
        </button>
      </span>
    );
  return (
    <div ref={ref} style={{ position: 'relative' }}>
      <button type="button" className="btn btn-sm btn-outline" aria-expanded={open} onClick={() => setOpen(!open)}>Eksportuj ▾</button>
      {open && (
        <div style={{ position: 'absolute', right: 0, top: 46, zIndex: 20, width: 220, background: '#fff', border: '1px solid var(--line)', borderRadius: 12, boxShadow: '0 12px 30px rgba(0,0,0,0.12)', padding: 6, display: 'flex', flexDirection: 'column' }}>
          {item('JSON (format solvera)', () => exportJson(stripPayload(result), name))}
          {item('CSV', () => exportCsv(result, name))}
          {transportItem}
          {item('iCal – kalendarz', () => exportIcal(result, name))}
          {item('PDF do druku', exportPdf)}
        </div>
      )}
    </div>
  );
}

function stripPayload({ payload, planName, ...r }) { return r; }

function SaveDialog({ result, payload, defaultName, onClose }) {
  const [name, setName] = useState(defaultName.endsWith('(przykład)') ? defaultName : `${defaultName}, wersja 1`);
  const [state, setState] = useState('edit'); // edit | saving | saved
  const [error, setError] = useState(null);
  async function save(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setState('saving'); setError(null);
    try {
      await api.savePlan({ name: name.trim(), competition: payload.competition, payload, result: stripPayload(result) });
      setState('saved');
    } catch (err) {
      setError(err.message); setState('edit');
    }
  }
  if (state === 'saved') {
    return (
      <Modal title="Zapisano" onClose={onClose} width={480}
        footer={<><button type="button" className="btn" onClick={onClose}>Zostań tutaj</button><button type="button" className="btn btn-primary" onClick={() => navigate('/')}>Strona główna</button></>}>
        <p style={{ fontSize: 15 }}>„{name}” jest zapisany i widoczny na stronie głównej.</p>
      </Modal>
    );
  }
  return (
    <Modal title="Zapisz plan" onClose={onClose} width={480}
      footer={<><button type="button" className="btn" onClick={onClose}>Anuluj</button><button type="submit" form="save-form" className="btn btn-primary" disabled={state === 'saving'}>{state === 'saving' ? 'Zapisuję…' : 'Zapisz'}</button></>}>
      <form id="save-form" onSubmit={save} style={{ display: 'flex', flexDirection: 'column', gap: 10, paddingTop: 14 }}>
        <label htmlFor="plan-name" style={{ fontSize: 14, fontWeight: 600 }}>Nazwa planu</label>
        <input id="plan-name" className="field-input" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
        <span className="hint">Plan pojawi się jako kafelek na stronie głównej.</span>
        {error && <div className="error-box">{error}</div>}
      </form>
    </Modal>
  );
}
