// Generator terminarza używany TYLKO przez mock backendu, żeby ekrany miały realistyczne dane.
// Prawdziwy terminarz liczy backend (solver CP-SAT). Tu: metoda kołowa + proste przypisanie dat, godzin i sędziów.
import { addDays, buildEventIndex, eachDay, parseIso } from '../utils/calendar.js';
import { buildTransportRequests } from '../utils/report.js';

const DAY_OFFSET_FROM_FRIDAY = { fri: 0, sat: 1, sun: 2, mon: 3, tue: 4, wed: 5, thu: 6 };

function circleRounds(teams) {
  const list = [...teams];
  if (list.length % 2) list.push(null); // pauza
  const n = list.length, rounds = [];
  const fixed = list[n - 1];
  let rot = list.slice(0, n - 1);
  for (let r = 0; r < n - 1; r++) {
    const pairs = [];
    const a = rot[0];
    pairs.push(r % 2 === 0 ? [a, fixed] : [fixed, a]);
    for (let i = 1; i < n / 2; i++) {
      const x = rot[i], y = rot[n - 1 - i];
      pairs.push(i % 2 === 1 ? [x, y] : [y, x]);
    }
    rounds.push(pairs.filter(([h, w]) => h && w));
    rot = [rot[n - 2], ...rot.slice(0, n - 2)];
  }
  return rounds;
}

/**
 * Weekendy (piątki) na kolejki. Twardo wykluczone: sobota lub niedziela w przerwie / oknie FIFA albo piątek w przerwie.
 * Święta z avoid: true omijamy tylko wtedy, gdy wolnych weekendów jest dość.
 */
function roundFridays(cal, count, warnings) {
  const idx = buildEventIndex(cal);
  const avoid = new Set((cal?.public_holidays || []).filter((h) => h.avoid).map((h) => h.date));
  const start = parseIso(cal?.season?.start || '2026-07-24');
  const end = cal?.season?.end || '2027-05-31';
  const d = new Date(start);
  while (d.getDay() !== 5) d.setDate(d.getDate() + 1);
  let fri = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const free = [];
  while (fri <= end) {
    const sat = addDays(fri, 1), sun = addDays(fri, 2);
    const hard = idx[fri]?.win || [sat, sun].some((x) => idx[x]?.win || idx[x]?.fifa);
    if (!hard) free.push({ fri, avoid: [sat, sun].some((x) => avoid.has(x)) });
    fri = addDays(fri, 7);
  }
  const preferred = free.filter((w) => !w.avoid);
  const chosen = preferred.length >= count ? preferred : free;
  if (chosen === free && free.some((w) => w.avoid) && free.length >= count) warnings.push('Część kolejek wypada w święta oznaczone „lepiej nie grać” – inaczej zabrakłoby weekendów.');
  return chosen.slice(0, count).map((w) => w.fri);
}

function attractivenessFn(teamsInfo) {
  const info = {};
  (teamsInfo?.teams || []).forEach((t) => { info[t.name] = t; });
  const maxTv = Math.max(1, ...Object.values(info).map((t) => t.tv_viewers || 0));
  const derby = new Set((teamsInfo?.derbies || []).map(([a, b]) => [a, b].sort().join('|')));
  return (h, a) => {
    const A = info[h], B = info[a];
    if (!A || !B) return 50;
    let s = 0.35 * ((A.power_rating || 50) + (B.power_rating || 50)) + 30 * (((A.tv_viewers || 0) + (B.tv_viewers || 0)) / (2 * maxTv));
    if (derby.has([h, a].sort().join('|'))) s += 15;
    return Math.max(0, Math.min(100, Math.round(s)));
  };
}

function conflictsWithNoHomeEvent(calendar, city, day) {
  const normalize = (value) => String(value || '').trim().toLocaleLowerCase('pl-PL');
  return (calendar?.local_events || []).some((event) =>
    event.wish === 'no_home'
    && event.date === day
    && normalize(event.city) === normalize(city)
  );
}

function overlappingForeignMatches(calendar, day, time) {
  const minutes = (value) => {
    const [hours, mins] = value.split(':').map(Number);
    return hours * 60 + mins;
  };
  return (calendar?.foreign_matches || []).filter((fixture) =>
    fixture.date === day
    && typeof fixture.time === 'string'
    && Math.abs(minutes(time) - minutes(fixture.time)) < 120
  );
}

function countBreaks(matches) {
  const seq = {};
  [...matches].sort((x, y) => x.round - y.round).forEach((m) => {
    (seq[m.home] = seq[m.home] || []).push([m.round, 'H']);
    (seq[m.away] = seq[m.away] || []).push([m.round, 'A']);
  });
  let b = 0;
  Object.values(seq).forEach((s) => { for (let i = 1; i < s.length; i++) if (s[i][1] === s[i - 1][1] && s[i][0] === s[i - 1][0] + 1) b++; });
  return b;
}

export function generateMockSchedule(payload) {
  const teams = payload?.input?.teams || [];
  if (teams.length < 2) throw new Error('Za mało drużyn – potrzeba co najmniej 2.');
  const legs = payload?.mode === 'pro' ? 2 : (payload?.input?.legs || 1);
  const leg1 = circleRounds(teams);
  const rounds = legs === 2 ? [...leg1, ...leg1.map((r) => r.map(([h, a]) => [a, h]))] : leg1;
  const cal = payload?.calendar;
  const warnings = [];

  let fridays = null;
  if (cal && payload?.mode === 'pro') {
    fridays = roundFridays(cal, rounds.length, warnings);
    if (fridays.length < rounds.length) {
      const e = new Error(`Brakuje ${rounds.length - fridays.length} wolnych weekendów na ${rounds.length} kolejek. Usuń część blokad albo zezwól na kolejki w tygodniu.`);
      e.errors = [{ file: 'calendar.json', message: e.message }];
      throw e;
    }
  }

  const score = attractivenessFn(payload?.teams);
  const hitThreshold = payload?.teams?.attractiveness?.hit_threshold ?? 70;
  const slots = [...(payload?.timeslots?.slots || [])].sort((x, y) => (x.reserve ? 1 : 0) - (y.reserve ? 1 : 0) || (y.value || 1) - (x.value || 1));
  const refs = payload?.referees?.referees || [];
  const cityOf = {};
  (payload?.teams?.teams || []).forEach((t) => { cityOf[t.name] = t.city; });
  if (slots.length && slots.filter((s) => !s.reserve).length < rounds[0].length) warnings.push('Za mało terminów w tygodniu na wszystkie mecze kolejki – część meczów dostała ten sam termin.');

  const matches = [];
  rounds.forEach((pairs, ri) => {
    const round = ri + 1;
    const ranked = pairs.map(([h, a]) => ({ h, a, att: score(h, a) })).sort((x, y) => y.att - x.att);
    const usedRefs = new Set();
    const usedSlots = new Set();
    const ordered = slots.length ? ranked.map((m, i) => {
      const preferred = Math.min(i, slots.length - 1);
      if (!fridays) return { ...m, slot: slots[preferred] };
      const slotDate = (slot) => addDays(fridays[ri], DAY_OFFSET_FROM_FRIDAY[slot.day] ?? 1);
      const available = slots.map((_, index) => index).filter((index) => !usedSlots.has(index));
      const homeSafe = available.filter((index) =>
        !conflictsWithNoHomeEvent(cal, cityOf[m.h], slotDate(slots[index]))
      );
      const candidates = homeSafe.length ? homeSafe : available;
      const selected = m.att < hitThreshold ? candidates[0] : candidates.reduce((best, index) => {
        const clashes = overlappingForeignMatches(cal, slotDate(slots[index]), slots[index].time).length;
        const bestClashes = best == null
          ? Infinity
          : overlappingForeignMatches(cal, slotDate(slots[best]), slots[best].time).length;
        return clashes < bestClashes ? index : best;
      }, null);
      const fallback = selected ?? available[0] ?? preferred;
      const selectedDate = slotDate(slots[fallback]);
      if (conflictsWithNoHomeEvent(cal, cityOf[m.h], selectedDate)) {
        warnings.push(`Mecz ${m.h}–${m.a} w dniu wydarzenia w mieście ${cityOf[m.h]}.`);
      }
      const foreignClashes = m.att >= hitThreshold
        ? overlappingForeignMatches(cal, selectedDate, slots[fallback].time)
        : [];
      foreignClashes.forEach((fixture) => {
        const estimateNote = fixture.confirmed ? '' : ' (godzina szacunkowa)';
        warnings.push(
          `Hit ${m.h}–${m.a} o ${slots[fallback].time} nakłada się na ${fixture.competition}: `
          + `${fixture.home}–${fixture.away} (${fixture.date} ${fixture.time}${estimateNote}).`
        );
      });
      usedSlots.add(fallback);
      return { ...m, slot: slots[fallback], foreignClashes };
    }) : ranked;
    ordered.forEach((m) => {
      const out = { round, home: m.h, away: m.a, ...(payload?.teams ? { attractiveness: m.att } : {}) };
      if (fridays && m.slot) {
        out.date = addDays(fridays[ri], DAY_OFFSET_FROM_FRIDAY[m.slot.day] ?? 1);
        out.time = m.slot.time;
        out.slot_value = m.slot.reserve ? 0 : m.slot.value;
        if (m.foreignClashes?.length) {
          out.foreign_match_conflicts = m.foreignClashes.map((fixture) => ({
            competition: fixture.competition,
            home: fixture.home,
            away: fixture.away,
            date: fixture.date,
            time: fixture.time,
            confirmed: fixture.confirmed,
          }));
        }
      } else if (fridays) {
        out.date = addDays(fridays[ri], 1);
      }
      if (refs.length) {
        const ref = [...refs].sort((x, y) => y.rating - x.rating).find((r) =>
          !usedRefs.has(r.id) && r.city !== cityOf[m.h] && r.city !== cityOf[m.a] && !(r.unavailable || []).includes(out.date));
        if (ref) { usedRefs.add(ref.id); out.referee = { id: ref.id, name: ref.name, city: ref.city }; }
      }
      matches.push(out);
    });
  });
  matches.sort((x, y) => x.round - y.round || String(x.date).localeCompare(String(y.date)) || String(x.time).localeCompare(String(y.time)));

  const result = {
    status: 'FEASIBLE',
    mode: payload?.mode || 'basic',
    matches,
    calendar: fridays ? { round_dates: Object.fromEntries(fridays.map((f, i) => [i + 1, f])) } : undefined,
    summary: { teams: teams.length, rounds: rounds.length, matches: matches.length, breaks: countBreaks(matches) },
    warnings
  };
  if (payload?.mode === 'pro') {
    result.reports = {
      hit_threshold: hitThreshold,
      transport_requests: buildTransportRequests({ ...result, payload }),
    };
  }
  return result;
}

/** „Generuj od kolejki X”: kolejki przed X zostają bez zmian, dalsze dostają nową kolejność (tylko w mocku). */
export function regenerateFrom(payload, previous, fromRound) {
  const fresh = generateMockSchedule(payload);
  const keep = (previous?.matches || []).filter((m) => m.round < fromRound);
  const rest = fresh.matches.filter((m) => m.round >= fromRound);
  const maxR = Math.max(...rest.map((m) => m.round));
  const dates = fresh.calendar?.round_dates || {};
  const remapped = rest.map((m) => {
    const round = fromRound + (maxR - m.round);
    const out = { ...m, round };
    if (m.date && dates[m.round] && dates[round]) {
      const offset = Math.round((parseIso(m.date) - parseIso(dates[m.round])) / 864e5);
      out.date = addDays(dates[round], offset);
    }
    return out;
  });
  const matches = [...keep, ...remapped].sort((x, y) => x.round - y.round || String(x.date).localeCompare(String(y.date)) || String(x.time).localeCompare(String(y.time)));
  const changed = remapped.length;
  const result = { ...fresh, matches, summary: { ...fresh.summary, breaks: countBreaks(matches), changed_matches: changed } };
  if (payload?.mode === 'pro') {
    result.reports = {
      hit_threshold: payload?.teams?.attractiveness?.hit_threshold ?? 70,
      transport_requests: buildTransportRequests({ ...result, payload, reports: undefined }),
    };
  }
  return result;
}
