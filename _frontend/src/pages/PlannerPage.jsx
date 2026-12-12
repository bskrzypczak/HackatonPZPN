import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import FileDrop from '../components/FileDrop.jsx';
import WeekSlotsEditor, { SLOT_LEVELS } from '../components/WeekSlotsEditor.jsx';
import BlockedCalendar from '../components/BlockedCalendar.jsx';
import LoadingOverlay from '../components/LoadingOverlay.jsx';
import Modal from '../components/Modal.jsx';
import { IconArrow, IconBolt } from '../components/Icons.jsx';
import { api, isMock } from '../api/index.js';
import { COMPETITIONS, useAppState } from '../state/AppState.jsx';
import { buildPayload, teamNames } from '../state/payload.js';
import { useGenerator } from '../state/useGenerator.js';
import { navigate } from '../state/router.js';
import { readJsonFile } from '../utils/files.js';
import { slotsFromTimeslots, timeslotOptions } from '../utils/timeslots.js';
import { formatDate } from '../utils/calendar.js';

export default function PlannerPage() {
  const { planner, updatePlanner } = useAppState();
  const [competitions, setCompetitions] = useState(null);
  const [competitionError, setCompetitionError] = useState(null);
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [fileError, setFileError] = useState(null);
  const gen = useGenerator();
  const pro = planner.mode === 'pro';
  const comp = COMPETITIONS.find((c) => c.id === planner.competition);

  useEffect(() => {
    let active = true;
    api.getCompetitions()
      .then((items) => { if (active) setCompetitions(items); })
      .catch((error) => { if (active) setCompetitionError(error.message); });
    return () => { active = false; };
  }, []);

  const validateOne = (key) => (data) => api.validateData({ [key]: data });
  const setSlots = useCallback((slots) => updatePlanner({ slots }), [updatePlanner]);
  const toggleDay = useCallback((d) => updatePlanner((p) => {
    const customBlocked = { ...p.customBlocked };
    if (customBlocked[d]) delete customBlocked[d]; else customBlocked[d] = true;
    return { customBlocked };
  }), [updatePlanner]);

  // wgranie timeslots.json / calendar.json zastępuje to, co jest w edytorze
  const slotsInput = useRef(null);
  const calInput = useRef(null);
  async function loadInto(kind, file) {
    setFileError(null);
    try {
      const { name, data } = await readJsonFile(file);
      const res = await api.validateData({ [kind]: data });
      if (!res.ok) { setFileError({ kind, messages: res.errors.map((e) => e.message) }); return; }
      if (kind === 'timeslots') updatePlanner({ slots: slotsFromTimeslots(data), winterMonths: data.winter_months || [], slotOptions: timeslotOptions(data) });
      else updatePlanner({ calendar: data, calendarFileName: name, customBlocked: {} });
    } catch (e) {
      setFileError({ kind, messages: [e.message] });
    }
  }

  const teamsCount = teamNames(planner, competitions).length;
  const payload = useMemo(() => buildPayload(planner, competitions), [planner, competitions]);
  const canGenerate = teamsCount >= 2;

  return (
    <>
      <TopBar active={planner.competition} />
      <main className="container page">
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', justifyContent: 'space-between', gap: 16 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <a href="#/" style={{ fontSize: 13, color: 'var(--red-text)', fontWeight: 600 }}>← Strona główna</a>
            <h1 style={{ fontSize: 38, lineHeight: 1.1 }}>Nowy terminarz</h1>
          </div>
          <div className="segmented" role="group" aria-label="Tryb">
            <button type="button" aria-pressed={!pro} onClick={() => updatePlanner({ mode: 'basic' })}>BASIC</button>
            <button type="button" aria-pressed={pro} onClick={() => updatePlanner({ mode: 'pro' })}>PRO</button>
          </div>
        </div>
        {!pro && <div className="card" style={{ padding: '14px 20px', fontSize: 14, color: 'var(--muted)' }}>Tryb BASIC liczy tylko to, czego wymaga regulamin konkursu: pary, gospodarzy i przerwy. Daty, godziny i sędziowie są w trybie PRO.</div>}
        {competitionError && <div className="error-box" role="alert">Nie można pobrać domyślnych list drużyn: {competitionError}. Wgraj teams.json albo sprawdź połączenie z backendem.</div>}

        <section className="card planner-top" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 20 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <label htmlFor="comp" className="step-label">1. Rozgrywki</label>
            <select id="comp" className="field-select" value={planner.competition} onChange={(e) => updatePlanner({ competition: e.target.value })}>
              {COMPETITIONS.map((c) => <option key={c.id} value={c.id}>{c.name} {c.season}</option>)}
            </select>
            <span className="hint">{teamsCount ? `${teamsCount} drużyn` : 'Brak domyślnej listy drużyn – wgraj teams.json'}{pro ? ', 2 rundy' : comp?.legs === 2 ? ', 2 rundy' : ''}</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <span className="step-label">2. Drużyny <span style={{ fontWeight: 500, textTransform: 'none', letterSpacing: 0, color: 'var(--muted)' }}>(opcjonalnie)</span></span>
            <FileDrop label="Prześlij listę (teams.json)" file={planner.teamsFile} onLoad={(f) => updatePlanner({ teamsFile: f })} onClear={() => updatePlanner({ teamsFile: null })}
              validate={validateOne('teams')} summary={(d) => `${d.teams.length} drużyn`} />
            <span className="hint">Domyślnie lista drużyn z wybranych rozgrywek.</span>
          </div>
          {pro && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <span className="step-label">3. Sędziowie</span>
              <FileDrop label="Wgraj listę sędziów (referees.json)" file={planner.refereesFile} onLoad={(f) => updatePlanner({ refereesFile: f })} onClear={() => updatePlanner({ refereesFile: null })}
                validate={validateOne('referees')} summary={(d) => `${d.referees.length} sędziów`} required />
              <span className="hint">Plik referees.json: miasto i rating każdego sędziego.</span>
            </div>
          )}
        </section>

        {pro && (
          <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <span className="step-label">4. Terminy meczów w tygodniu</span>
                <span style={{ fontSize: 14, color: 'var(--muted)' }}>Kliknij w dzień, żeby dodać mecz (2 h). Przeciągnij mecz, żeby go przesunąć, kliknij, żeby zmienić atrakcyjność.</span>
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
                {SLOT_LEVELS.map((l) => <span key={l.label} className="chip" style={{ background: l.bg, color: l.fg, border: l.border }}>{l.label}</span>)}
                <button type="button" className="btn btn-sm btn-outline" style={{ marginLeft: 8 }} onClick={() => slotsInput.current?.click()}>Wgraj timeslots.json</button>
                <input ref={slotsInput} type="file" accept=".json" className="visually-hidden" tabIndex={-1} onChange={(e) => { loadInto('timeslots', e.target.files?.[0]); e.target.value = ''; }} />
              </div>
            </div>
            {fileError?.kind === 'timeslots' && <div className="error-box" role="alert">Plik ma błędy:<ul>{fileError.messages.map((m, i) => <li key={i}>{m}</li>)}</ul></div>}
            <WeekSlotsEditor slots={planner.slots} onChange={setSlots} />
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
              <label htmlFor="final-sim" style={{ fontSize: 14, fontWeight: 600 }}>Mecze o stawkę o jednej godzinie</label>
              <select id="final-sim" className="field-select" style={{ width: 'auto', height: 40 }}
                value={planner.slotOptions?.final_rounds_simultaneous || 0}
                onChange={(e) => updatePlanner((p) => ({ slotOptions: { ...p.slotOptions, final_rounds_simultaneous: Number(e.target.value) } }))}>
                <option value={0}>nie</option>
                <option value={1}>w ostatniej kolejce</option>
                <option value={2}>w dwóch ostatnich kolejkach</option>
              </select>
              <span className="hint">Drużyny walczące o mistrzostwo i utrzymanie grają równocześnie, nikt nie zna wcześniej wyników rywali.</span>
            </div>
          </section>
        )}

        {pro && (
          <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <span className="step-label">5. Kiedy nie gramy</span>
                <span style={{ fontSize: 14, color: 'var(--muted)' }}>Kliknij dzień, żeby go zablokować. Filtry pokazują i ukrywają rodzaje wydarzeń.</span>
              </div>
              <button type="button" className="btn btn-sm btn-outline" onClick={() => calInput.current?.click()}>Wgraj calendar.json</button>
              <input ref={calInput} type="file" accept=".json" className="visually-hidden" tabIndex={-1} onChange={(e) => { loadInto('calendar', e.target.files?.[0]); e.target.value = ''; }} />
            </div>
            {fileError?.kind === 'calendar' && <div className="error-box" role="alert">Plik ma błędy:<ul>{fileError.messages.map((m, i) => <li key={i}>{m}</li>)}</ul></div>}
            <BlockedCalendar key={planner.calendarFileName || 'default'} calendar={planner.calendar} customBlocked={planner.customBlocked} onToggleDay={toggleDay} />
          </section>
        )}

        <div className="no-print" style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12, paddingTop: 8 }}>
          <button type="button" className="btn" onClick={() => navigate('/')}>Anuluj</button>
          <button type="button" className="btn btn-primary" style={{ height: 52, padding: '0 28px', fontSize: 16 }} disabled={!canGenerate} onClick={() => setSummaryOpen(true)}>
            Dalej <IconArrow color="#F3E3B0" />
          </button>
        </div>
      </main>

      {summaryOpen && (
        <SummaryModal
          planner={planner}
          payload={payload}
          onBack={() => setSummaryOpen(false)}
          onGenerate={() => { setSummaryOpen(false); gen.start(payload); }}
        />
      )}
      {gen.running && (
        <LoadingOverlay
          subtitle={`${comp?.name || ''} ${comp?.season || ''}${isMock ? ' (tryb demo, bez backendu)' : ''}`}
          job={gen.job} facts={gen.facts} error={gen.error}
          onCancel={gen.cancel} onBack={gen.dismiss}
        />
      )}
    </>
  );
}

function Row({ label, children }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 16, padding: '14px 0', borderBottom: '1px solid var(--line-soft)' }}>
      <span style={{ fontSize: 14, color: 'var(--muted)' }}>{label}</span>
      <span style={{ fontSize: 14, fontWeight: 600, textAlign: 'right', display: 'flex', flexWrap: 'wrap', justifyContent: 'flex-end', gap: 6, maxWidth: 380 }}>{children}</span>
    </div>
  );
}

function SummaryModal({ planner, payload, onBack, onGenerate }) {
  const comp = COMPETITIONS.find((c) => c.id === planner.competition);
  const pro = planner.mode === 'pro';
  const slots = planner.slots;
  const top = slots.filter((s) => s.v === 2).length;
  const reserve = slots.filter((s) => s.v === 3).length;
  const cal = payload.calendar;
  const custom = Object.keys(planner.customBlocked).length;
  const euroDays = (cal?.european_dates || []).reduce((s, e) => s + e.dates.length, 0);
  return (
    <Modal title="Podsumowanie" eyebrow="Krok końcowy" onClose={onBack}
      footer={<>
        <button type="button" className="btn" onClick={onBack}>← Wstecz</button>
        <button type="button" className="btn btn-red" style={{ height: 52 }} onClick={onGenerate}><IconBolt color="#fff" />Generuj terminarz</button>
      </>}>
      <Row label="Rozgrywki">{comp?.name} {comp?.season}</Row>
      <Row label="Drużyny">{payload.input.teams.length}{planner.teamsFile ? ` (${planner.teamsFile.name})` : ' (lista domyślna)'}</Row>
      {pro && <Row label="Sędziowie">{planner.refereesFile ? `${planner.refereesFile.data.referees.length} (${planner.refereesFile.name})` : 'nie wgrano – bez obsady sędziów'}</Row>}
      {pro && <Row label="Terminy w tygodniu">{slots.length}, w tym {top} top i {reserve} rezerwowy</Row>}
      {pro && cal?.season && <Row label="Sezon">{formatDate(cal.season.start)} – {formatDate(cal.season.end)}</Row>}
      {pro && (
        <Row label="Bez meczów">
          {(cal?.blocked || []).filter((b) => b.reason !== 'zablokowane ręcznie').map((b, i) => <span key={i} className="chip" style={{ background: '#E7ECF0', color: '#3E4C59' }}>{b.reason} {formatDate(b.from).slice(0, 5)}–{formatDate(b.to).slice(0, 5)}</span>)}
          {cal?.national_team_windows?.length > 0 && <span className="chip" style={{ background: '#E3ECF8', color: '#1D4F91' }}>{cal.national_team_windows.length} okna FIFA</span>}
          {euroDays > 0 && <span className="chip" style={{ background: '#FBF1D3', color: '#7A5A00' }}>Puchary europejskie</span>}
          {cal?.public_holidays?.length > 0 && <span className="chip" style={{ background: '#FBE4E8', color: '#B0122B' }}>{cal.public_holidays.length} świąt</span>}
          {cal?.local_events?.length > 0 && <span className="chip" style={{ background: 'var(--green-bg)', color: 'var(--green)' }}>{cal.local_events.length} wydarzenia lokalne</span>}
          {custom > 0 && <span className="chip" style={{ background: '#ECE7E5', color: '#3A3536' }}>{custom} dni zablokowanych ręcznie</span>}
        </Row>
      )}
    </Modal>
  );
}
