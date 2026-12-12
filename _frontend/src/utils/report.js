// Raport planu: hity na kolejkę, drużyny (wzór dom/wyjazd, przerwy, kilometry) i sędziowie (mecze, kilometry).
// Najpierw bierzemy `result.reports` z backendu; czego tam nie ma, liczymy z meczów i plików z zadania
// (tak samo jak backend: przerwa = dwa kolejne mecze po tej samej stronie, km = podróż w obie strony).

export const HIT_THRESHOLD = 70;
const EARTH_KM = 6371;

function distanceKm(a, b) {
  if (![a?.lat, a?.lon, b?.lat, b?.lon].every((v) => typeof v === 'number')) return null;
  const rad = (d) => (d * Math.PI) / 180;
  const dLat = rad(b.lat - a.lat), dLon = rad(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_KM * Math.asin(Math.sqrt(Math.min(1, h)));
}

function countBreaks(pattern) {
  let b = 0;
  for (let i = 1; i < pattern.length; i++) if (pattern[i] !== '-' && pattern[i] === pattern[i - 1]) b++;
  return b;
}

export function buildReport(result) {
  const matches = result?.matches || [];
  const payload = result?.payload || {};
  const backend = result?.reports || {};
  const rounds = Math.max(0, ...matches.map((m) => m.round));
  const teamInfo = Object.fromEntries((payload.teams?.teams || []).map((t) => [t.name, t]));
  const refInfo = Object.fromEntries((payload.referees?.referees || []).map((r) => [r.id, r]));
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
  if (backend.referees?.length) referees = backend.referees.map((r) => ({ ...r }));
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
    referees = Object.values(acc).map((r) => ({ ...r, travel_km: r.complete ? Math.round(r.travel_km) : null }));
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
