// Mock backendu: ten sam interfejs co http-backend.js, wszystko w przeglądarce.
// Zadania generowania „trwają” kilka sekund i przechodzą przez te same etapy co prawdziwy solver.
// Zapisane plany trzymamy w localStorage.
import { generateMockSchedule, regenerateFrom } from './mock-generator.js';
import { COMPETITIONS } from '../state/AppState.jsx';
import sampleTeams from '../mock/sample/teams.json';
import sampleTimeslots from '../mock/sample/timeslots.json';
import sampleCalendar from '../mock/sample/calendar.json';
import sampleReferees from '../mock/sample/referees.json';

const delay = (ms) => new Promise((r) => setTimeout(r, ms));
const PLANS_KEY = 'pzpn.plans.v1';
const jobs = new Map();

export const STAGES = [
  { id: 'calendar', label: 'Kalendarz', ms: 1800 },
  { id: 'pairs', label: 'Pary i gospodarze', ms: 4200 },
  { id: 'slots', label: 'Godziny', ms: 1800 },
  { id: 'referees', label: 'Sędziowie', ms: 1500 }
];

// ---------------------------------------------------------------- walidacja plików
function validateFiles({ teams, referees, calendar, timeslots }) {
  const errors = [];
  const err = (file, message) => errors.push({ file, message });
  if (teams !== undefined && teams !== null) {
    if (!Array.isArray(teams.teams) || !teams.teams.length) err('teams.json', 'Brak listy „teams” albo jest pusta.');
    else teams.teams.forEach((t, i) => { if (!t?.name) err('teams.json', `Drużyna nr ${i + 1} nie ma pola „name”.`); });
    const names = new Set((teams.teams || []).map((t) => t?.name));
    (teams.shared_stadiums || []).flat().forEach((n) => { if (!names.has(n)) err('teams.json', `„shared_stadiums”: nieznana drużyna „${n}”.`); });
  }
  if (referees !== undefined && referees !== null) {
    if (!Array.isArray(referees.referees) || !referees.referees.length) err('referees.json', 'Brak listy „referees” albo jest pusta.');
    else referees.referees.forEach((r, i) => {
      if (!r?.id) err('referees.json', `Sędzia nr ${i + 1} nie ma pola „id”.`);
      if (!r?.city) err('referees.json', `Sędzia ${r?.id || i + 1} nie ma pola „city”.`);
    });
  }
  if (calendar !== undefined && calendar !== null) {
    if (!calendar.season?.start || !calendar.season?.end) err('calendar.json', 'Brak dat sezonu („season.start”, „season.end”).');
    else if (calendar.season.start > calendar.season.end) err('calendar.json', 'Początek sezonu jest po jego końcu.');
  }
  if (timeslots !== undefined && timeslots !== null) {
    if (!Array.isArray(timeslots.slots) || !timeslots.slots.length) err('timeslots.json', 'Brak listy „slots” albo jest pusta.');
    else timeslots.slots.forEach((s, i) => {
      if (!['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'].includes(s?.day)) err('timeslots.json', `Slot nr ${i + 1}: nieznany dzień „${s?.day}”.`);
      if (!/^\d{1,2}:\d{2}$/.test(s?.time || '')) err('timeslots.json', `Slot nr ${i + 1}: godzina musi mieć format GG:MM.`);
    });
  }
  return { ok: errors.length === 0, errors };
}

// ---------------------------------------------------------------- plany
function loadPlans() {
  try { return JSON.parse(localStorage.getItem(PLANS_KEY) || 'null'); } catch { return null; }
}
function storePlans(plans) {
  try { localStorage.setItem(PLANS_KEY, JSON.stringify(plans)); } catch { /* pełny lub zablokowany localStorage */ }
}
function seedPlans() {
  const payload = {
    mode: 'pro', competition: 'ekstraklasa',
    input: { teams: sampleTeams.teams.map((t) => t.name), legs: 2, scored: [] },
    teams: sampleTeams, referees: sampleReferees, calendar: sampleCalendar, timeslots: sampleTimeslots
  };
  const plans = [{
    id: 'demo-ekstraklasa', name: 'PKO BP Ekstraklasa 2026/27 (przykład)', competition: 'ekstraklasa',
    created_at: new Date().toISOString(), payload, result: generateMockSchedule(payload)
  }];
  storePlans(plans);
  return plans;
}
const summaryOf = ({ result, payload, ...p }) => ({ ...p, summary: result?.summary, season: payload?.calendar?.season || null });

// ---------------------------------------------------------------- API
export const mockBackend = {
  async getCompetitions() {
    await delay(150);
    return COMPETITIONS.map((c) => ({ ...c, default_teams: c.id === 'ekstraklasa' ? sampleTeams.teams.map((t) => t.name) : Array.from({ length: c.teams || 16 }, (_, i) => `Drużyna ${i + 1}`) }));
  },

  async validateData(files) {
    await delay(250);
    return validateFiles(files);
  },

  async startGeneration(payload) {
    await delay(200);
    const check = validateFiles(payload);
    if (!check.ok) return Promise.reject(Object.assign(new Error('Dane wejściowe mają błędy.'), { status: 400, errors: check.errors }));
    const id = `job-${Date.now().toString(36)}`;
    const job = { job_id: id, status: 'running', stage: STAGES[0].id, progress: 0, started: Date.now(), payload, best: null };
    jobs.set(id, job);
    return { job_id: id };
  },

  async getJob(id) {
    await delay(60);
    const job = jobs.get(id);
    if (!job) return Promise.reject(Object.assign(new Error('Nie ma takiego zadania.'), { status: 404 }));
    if (job.status !== 'running') return strip(job);
    const total = STAGES.reduce((s, x) => s + x.ms, 0);
    const t = Date.now() - job.started;
    let acc = 0, stage = STAGES[STAGES.length - 1].id;
    for (const s of STAGES) { if (t < acc + s.ms) { stage = s.id; break; } acc += s.ms; }
    job.stage = stage;
    job.progress = Math.min(0.99, t / total);
    if (t >= total) {
      try {
        const opts = job.payload.options || {};
        job.result = opts.from_round && opts.previous_schedule
          ? regenerateFrom(job.payload, { matches: opts.previous_schedule }, opts.from_round)
          : generateMockSchedule(job.payload);
        job.status = 'done';
        job.progress = 1;
        job.best = { breaks: job.result.summary.breaks };
      } catch (e) {
        job.status = 'failed';
        job.error = { message: e.message, errors: e.errors || [] };
      }
    } else if (stage === 'pairs' || stage === 'slots' || stage === 'referees') {
      const teams = job.payload.input.teams.length;
      job.best = { breaks: Math.max(teams - 2, Math.round(teams * 3 * (1 - job.progress))) };
    }
    return strip(job);
  },

  async cancelJob(id) {
    const job = jobs.get(id);
    if (job && job.status === 'running') job.status = 'cancelled';
    return { ok: true };
  },

  async listPlans() {
    await delay(120);
    const plans = loadPlans() || seedPlans();
    return plans.map(summaryOf);
  },

  async getPlan(id) {
    await delay(120);
    const plan = (loadPlans() || seedPlans()).find((p) => p.id === id);
    if (!plan) return Promise.reject(Object.assign(new Error('Nie znaleziono planu.'), { status: 404 }));
    return plan;
  },

  async savePlan({ name, competition, payload, result }) {
    await delay(200);
    const plans = loadPlans() || seedPlans();
    const plan = { id: `plan-${Date.now().toString(36)}`, name, competition, created_at: new Date().toISOString(), payload, result };
    storePlans([plan, ...plans]);
    return summaryOf(plan);
  },

  async deletePlan(id) {
    storePlans((loadPlans() || []).filter((p) => p.id !== id));
    return { ok: true };
  }
};

function strip({ payload, started, ...job }) { return job; }
