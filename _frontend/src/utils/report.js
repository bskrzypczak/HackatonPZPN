// Raport planu: hity na kolejkę, drużyny (wzór dom/wyjazd, przerwy, kilometry) i sędziowie (mecze, kilometry).
// Najpierw bierzemy `result.reports` z backendu; czego tam nie ma, liczymy z meczów i plików z zadania
// (tak samo jak backend: przerwa = dwa kolejne mecze po tej samej stronie, km = podróż w obie strony).

export const HIT_THRESHOLD = 70;
const EARTH_KM = 6371;

function oneWayDistanceKm(a, b) {
  if (![a?.lat, a?.lon, b?.lat, b?.lon].every(Number.isFinite)) return null;
  const rad = (d) => (d * Math.PI) / 180;
  const dLat = rad(b.lat - a.lat), dLon = rad(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_KM * Math.asin(Math.sqrt(Math.min(1, h)));
}

function distanceKm(a, b) {
  const oneWay = oneWayDistanceKm(a, b);
  return oneWay == null ? null : 2 * oneWay;
}

function shiftTime(time, offset) {
  if (!/^\d{2}:\d{2}$/.test(time || '')) return null;
  const [hours, minutes] = time.split(':').map(Number);
  const total = hours * 60 + minutes + offset;
  const dayOffset = Math.floor(total / 1440);
  const normalized = ((total % 1440) + 1440) % 1440;
  const label = `${String(Math.floor(normalized / 60)).padStart(2, '0')}:${String(normalized % 60).padStart(2, '0')}`;
  if (dayOffset > 0) return `${label} (+${dayOffset} dzień)`;
  if (dayOffset < 0) return `${label} (${dayOffset} dzień)`;
  return label;
}

function averageAttendance(team) {
  if (Number.isFinite(team?.attendance_2026_27_so_far)) return team.attendance_2026_27_so_far;
  const values = Object.values(team?.attendance || {}).filter(Number.isFinite);
  return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
}

function estimateAwayFans(home, away) {
  const capacity = home?.capacity;
  const attendance = averageAttendance(away);
  if (!Number.isFinite(capacity) || attendance == null) return null;
  return Math.floor(Math.min(0.05 * capacity, 0.1 * attendance) / 50 + 0.5) * 50;
}

function transportRow(match, home, away, config) {
  const kickoff = match.time;
  const notes = [...config.notes];
  if (!match.date) notes.push('Brak daty meczu.');
  if (!shiftTime(kickoff, 0)) notes.push('Brak poprawnej godziny meczu; nie wyliczono okien transportu.');
  if (!home?.stadium) notes.push('Brak stadionu gospodarza w danych drużyn.');
  const estimate = estimateAwayFans(home, away);
  if (estimate == null) notes.push('Brak pojemności stadionu gospodarza lub danych frekwencji gości do oszacowania liczby kibiców.');
  const shifted = (offset) => shiftTime(kickoff, offset);
  const window = (start, end) => {
    const first = shifted(start), last = shifted(end);
    return first && last ? `${first}–${last}` : null;
  };
  if (config.kind === 'pociąg') notes.push('Godziny konkretnych kursów do potwierdzenia w rozkładzie PKP Intercity.');
  return {
    adresat: config.recipient,
    rodzaj: config.kind,
    data: match.date || null,
    mecz: `${match.home || ''} – ${match.away || ''}`,
    stadion: home?.stadium || null,
    godzina_meczu: kickoff || null,
    skad: config.origin,
    dokad: config.destination,
    przyjazd_najpozniej: shifted(config.arrival),
    powrot_najwczesniej: shifted(config.return),
    kursy_od: config.outbound ? window(...config.outbound) : null,
    kursy_do: config.inbound ? window(...config.inbound) : null,
    szacowana_liczba_kibicow_gosci: estimate,
    uwagi: [...new Set(notes)].join('; '),
  };
}

export function buildTransportRequests(result) {
  if (Array.isArray(result?.reports?.transport_requests)) return result.reports.transport_requests;
  const matches = result?.matches || [];
  const teams = Object.fromEntries((result?.payload?.teams?.teams || []).map((team) => [team.name, team]));
  const threshold = result?.payload?.teams?.attractiveness?.hit_threshold
    ?? result?.reports?.hit_threshold
    ?? HIT_THRESHOLD;
  const rows = [];
  matches.forEach((match) => {
    if (!Number.isFinite(match.attractiveness) || match.attractiveness < threshold) return;
    const home = teams[match.home] || {};
    const away = teams[match.away] || {};
    const homeCity = home.city || '';
    const awayCity = away.city || '';
    const sameCity = Boolean(homeCity && awayCity)
      && homeCity.trim().toLocaleLowerCase('pl-PL') === awayCity.trim().toLocaleLowerCase('pl-PL');
    const distance = oneWayDistanceKm(away, home);
    const commonNotes = [];
    if (!homeCity) commonNotes.push('Brak miasta gospodarza w danych drużyn.');
    if (!awayCity) commonNotes.push('Brak miasta gości w danych drużyn.');

    if (!sameCity && (distance == null || distance >= 50)) {
      const trainNotes = [...commonNotes];
      if (distance == null) trainNotes.push('Nie sprawdzono progu 50 km: brak współrzędnych stadionów.');
      rows.push(transportRow(match, home, away, {
        kind: 'pociąg',
        recipient: 'PKP Intercity',
        origin: awayCity,
        destination: homeCity,
        arrival: -150,
        return: 150,
        notes: trainNotes,
      }));
    }
    rows.push(transportRow(match, home, away, {
      kind: 'autobus',
      recipient: `Komunikacja miejska ${homeCity}`.trim(),
      origin: `Dworzec kolejowy ${homeCity}`.trim(),
      destination: home.stadium || '',
      arrival: -30,
      return: 110,
      outbound: [-120, -30],
      inbound: [110, 170],
      notes: commonNotes,
    }));
  });
  return rows;
}

function countBreaks(pattern) {
  let b = 0;
  for (let i = 1; i < pattern.length; i++) if (pattern[i] !== '-' && pattern[i] === pattern[i - 1]) b++;
  return b;
}

function refereeStreaks(matches) {
  const roundsByReferee = {};
  matches.forEach((match) => {
    if (!match.referee || !Number.isInteger(match.round)) return;
    const id = typeof match.referee === 'object' ? match.referee.id : match.referee;
    if (!id) return;
    (roundsByReferee[id] = roundsByReferee[id] || []).push(match.round);
  });
  return Object.fromEntries(Object.entries(roundsByReferee).map(([id, rounds]) => {
    const uniqueRounds = [...new Set(rounds)].sort((a, b) => a - b);
    let longest = 0, current = 0, previous = null;
    uniqueRounds.forEach((round) => {
      current = round === previous + 1 ? current + 1 : 1;
      longest = Math.max(longest, current);
      previous = round;
    });
    return [id, longest];
  }));
}

export function buildReport(result) {
  const matches = result?.matches || [];
  const payload = result?.payload || {};
  const backend = result?.reports || {};
  const transportRequests = Array.isArray(backend.transport_requests) ? backend.transport_requests : null;
  const rounds = Math.max(0, ...matches.map((m) => m.round));
  const teamInfo = Object.fromEntries((payload.teams?.teams || []).map((t) => [t.name, t]));
  const refInfo = Object.fromEntries((payload.referees?.referees || []).map((r) => [r.id, r]));
  const streaksByReferee = refereeStreaks(matches);
  const names = [...new Set(matches.flatMap((m) => [m.home, m.away]))].sort((a, b) => a.localeCompare(b, 'pl'));

  // --- hity na kolejkę
  const threshold = backend.hit_threshold ?? HIT_THRESHOLD;
  const hasAttr = matches.some((m) => m.attractiveness != null);
  let hits = null;
  if (backend.hits_by_round?.length) hits = backend.hits_by_round.map((h) => ({ round: h.round, hits: h.hits }));
  else if (hasAttr) {
    hits = Array.from({ length: rounds }, (_, i) => ({
      round: i + 1,
      hits: matches.filter((m) => m.round === i + 1 && (m.attractiveness ?? 0) >= threshold).length
    }));
  }

  // --- drużyny
  const backendTeams = Object.fromEntries((backend.teams || []).map((t) => [t.team, t]));
  const teams = names.map((name) => {
    const b = backendTeams[name];
    const slots = Array(rounds).fill('-');
    matches.forEach((m) => {
      if (m.home === name) slots[m.round - 1] = 'H';
      if (m.away === name) slots[m.round - 1] = 'A';
    });
    const pattern = b?.home_away_pattern || slots.join('');
    let km = b ? b.travel_km : null;
    if (!b) {
      const home = teamInfo[name];
      const trips = matches.filter((m) => m.away === name).map((m) => distanceKm(home, teamInfo[m.home]));
      km = trips.length && trips.every((d) => d != null) ? Math.round(trips.reduce((s, d) => s + 2 * d, 0)) : null;
    }
    return { team: name, pattern, breaks: b?.breaks ?? countBreaks(pattern), away: pattern.split('A').length - 1, km };
  });

  // --- sędziowie
  let referees = null;
  if (backend.referees?.length) referees = backend.referees.map((r) => ({
    ...r,
    longestStreak: streaksByReferee[r.id] || 0,
  }));
  else if (matches.some((m) => m.referee)) {
    const acc = {};
    matches.forEach((m) => {
      if (!m.referee) return;
      const id = typeof m.referee === 'object' ? m.referee.id : m.referee;
      const info = refInfo[id] || (typeof m.referee === 'object' ? m.referee : { id });
      const r = (acc[id] = acc[id] || { id, name: info.name || id, city: info.city || '', matches: 0, travel_km: 0, complete: true });
      r.matches += 1;
      const d = distanceKm(refInfo[id], teamInfo[m.home]);
      if (d == null) r.complete = false; else r.travel_km += 2 * d;
    });
    referees = Object.values(acc).map((r) => ({
      ...r,
      travel_km: r.complete ? Math.round(r.travel_km) : null,
      longestStreak: streaksByReferee[r.id] || 0,
    }));
  }
  if (referees) referees.sort((a, b) => b.matches - a.matches || String(a.name).localeCompare(String(b.name), 'pl'));

  // --- podsumowanie
  const n = names.length;
  const legs = rounds && n ? Math.round(rounds / (n % 2 ? n : n - 1)) : 1;
  const minBreaks = n >= 4 && n % 2 === 0 ? (legs === 2 ? 3 * n - 6 : n - 2) : null;
  const totalBreaks = teams.reduce((s, t) => s + t.breaks, 0);
  const kms = teams.map((t) => t.km).filter((k) => k != null);
  return {
    rounds, threshold, hits, teams, referees,
    transportRequests,
    summary: {
      teams: n,
      matches: matches.length,
      breaks: totalBreaks,
      minBreaks,
      hitsTotal: hits ? hits.reduce((s, h) => s + h.hits, 0) : null,
      hitsAvg: hits && hits.length ? hits.reduce((s, h) => s + h.hits, 0) / hits.length : null,
      kmTotal: kms.length === teams.length && kms.length ? kms.reduce((s, k) => s + k, 0) : null,
      refKmTotal: referees && referees.every((r) => r.travel_km != null) ? referees.reduce((s, r) => s + r.travel_km, 0) : null
    }
  };
}
