// Implementacja API na prawdziwym backendzie. Kontrakt: frontend/API.md.
import { request } from './http.js';

export const httpBackend = {
  getCompetitions: () => request('GET', '/api/competitions'),
  validateData: (files) => request('POST', '/api/validate', files),
  startGeneration: (payload) => request('POST', '/api/jobs', payload),
  getJob: (jobId, opts) => request('GET', `/api/jobs/${encodeURIComponent(jobId)}`, undefined, opts),
  cancelJob: (jobId) => request('DELETE', `/api/jobs/${encodeURIComponent(jobId)}`),
  listPlans: () => request('GET', '/api/plans'),
  getPlan: (id) => request('GET', `/api/plans/${encodeURIComponent(id)}`),
  savePlan: (plan) => request('POST', '/api/plans', plan),
  deletePlan: (id) => request('DELETE', `/api/plans/${encodeURIComponent(id)}`)
};
