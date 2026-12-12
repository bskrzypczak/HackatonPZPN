// Jedno wejście do warstwy danych. Ekrany importują tylko stąd.
import { USE_MOCK, POLL_INTERVAL_MS } from './config.js';
import { httpBackend } from './http-backend.js';
import { mockBackend } from './mock-backend.js';

export { ApiError } from './http.js';
export const api = USE_MOCK ? mockBackend : httpBackend;
export const isMock = USE_MOCK;

/**
 * Odpytuje zadanie aż do końca. `onUpdate(job)` dostaje każdy stan (etap, postęp, najlepszy wynik).
 * Zwraca końcowy stan zadania ({ status: 'done', result } albo 'failed' / 'cancelled').
 */
export async function waitForJob(jobId, onUpdate, { signal, intervalMs = POLL_INTERVAL_MS } = {}) {
  for (;;) {
    if (signal?.aborted) throw new DOMException('Przerwano', 'AbortError');
    const job = await api.getJob(jobId, { signal });
    onUpdate?.(job);
    if (['done', 'failed', 'cancelled'].includes(job.status)) return job;
    await new Promise((r) => setTimeout(r, intervalMs));
  }
}
