// Składa zadanie dla backendu z tego, co użytkownik wyklikał i wgrał w kreatorze.
// Format opisuje frontend/API.md (POST /api/jobs).
import { COMPETITIONS } from './AppState.jsx';
import { calendarWithCustom } from '../utils/calendar.js';
import { timeslotsFromSlots } from '../utils/timeslots.js';

/** Lista drużyn: z wgranego teams.json, a bez niego domyślna lista rozgrywek (z /api/competitions). */
export function teamNames(planner, competitions) {
  if (planner.teamsFile?.data?.teams?.length) return planner.teamsFile.data.teams.map((t) => t.name);
  const c = (competitions || []).find((x) => x.id === planner.competition);
  return c?.default_teams || [];
}

/** Translate planner state to the jobs API contract, keeping PRO-only files out of BASIC requests. */
export function buildPayload(planner, competitions, options = {}) {
  const comp = COMPETITIONS.find((c) => c.id === planner.competition);
  const pro = planner.mode === 'pro';
  return {
    mode: planner.mode,                              // 'basic' | 'pro'
    competition: planner.competition,
    // plik konkursowy (format solvera): drużyny + liczba rund; PRO zawsze liczy dwie rundy z lustrem
    input: { teams: teamNames(planner, competitions), legs: pro ? 2 : (comp?.legs || 1), scored: [] },
    // pliki PRO (null = nie podano); w BASIC backend je ignoruje
    teams: pro ? planner.teamsFile?.data || null : null,
    referees: pro ? planner.refereesFile?.data || null : null,
    calendar: pro ? calendarWithCustom(planner.calendar, planner.customBlocked) : null,
    timeslots: pro ? timeslotsFromSlots(planner.slots, planner.winterMonths, planner.slotOptions) : null,
    options                                         // np. { from_round, previous_schedule }
  };
}
