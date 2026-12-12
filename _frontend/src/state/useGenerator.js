import { useCallback, useRef, useState } from 'react';
import { api, waitForJob } from '../api/index.js';
import { useAppState } from './AppState.jsx';
import { navigate } from './router.js';
import { buildFacts } from '../utils/facts.js';

/**
 * Uruchamia generowanie: POST /api/jobs, potem odpytywanie GET /api/jobs/{id} aż do wyniku.
 * Zwraca { running, job, error, facts, start(payload), cancel(), dismiss() }.
 */
export function useGenerator() {
  const { setResult, setLastPayload } = useAppState();
  const [running, setRunning] = useState(false);
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);
  const [facts, setFacts] = useState([]);
  const ctrl = useRef(null);

  const start = useCallback(async (payload) => {
    setError(null); setJob(null); setRunning(true); setFacts(buildFacts(payload));
    setLastPayload(payload);
    ctrl.current = new AbortController();
    try {
      const { job_id } = await api.startGeneration(payload);
      ctrl.current.jobId = job_id;
      const final = await waitForJob(job_id, setJob, { signal: ctrl.current.signal });
      if (final.status === 'done') {
        setResult({ ...final.result, payload });
        setRunning(false);
        navigate('/result');
      } else if (final.status === 'failed') {
        setError(final.error || { message: 'Solver nie znalazł terminarza.' });
      } else {
        setRunning(false);
      }
    } catch (e) {
      if (e.name === 'AbortError') { setRunning(false); return; }
      setError({ message: e.message, errors: e.errors || [] });
    }
  }, [setResult, setLastPayload]);

  const cancel = useCallback(async () => {
    const id = ctrl.current?.jobId;
    ctrl.current?.abort();
    setRunning(false);
    if (id) { try { await api.cancelJob(id); } catch { /* zadanie mogło się już skończyć */ } }
  }, []);

  const dismiss = useCallback(() => { setRunning(false); setError(null); }, []);
  return { running, job, error, facts, start, cancel, dismiss };
}
