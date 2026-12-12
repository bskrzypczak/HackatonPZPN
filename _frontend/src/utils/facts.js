// Ciekawostki na ekranie ładowania – liczone z danych zadania, bez zmyślonych liczb.
const fmtBig = (digits) => (digits >= 13 ? `liczba ${digits}-cyfrowa` : null);

function factorialDigits(n) {
  let s = 0;
  for (let i = 2; i <= n; i++) s += Math.log10(i);
  return Math.floor(s) + 1;
}
function factorialText(n) {
  if (n <= 20) { let f = 1n; for (let i = 2n; i <= BigInt(n); i++) f *= i; return f.toLocaleString('pl-PL'); }
  return `liczba ${factorialDigits(n)}-cyfrowa`;
}

export function buildFacts(payload) {
  const n = payload?.input?.teams?.length || 0;
  if (n < 2) return ['Układamy terminarz…'];
  const nEven = n % 2 ? n + 1 : n;
  const perLeg = (n * (n - 1)) / 2;
  const legs = payload?.input?.legs || 1;
  const digits = Math.floor(perLeg * Math.log10(2)) + 1;
  const facts = [
    `Dla ${n} drużyn samych wyborów gospodarza w jednej rundzie jest 2^${perLeg} – to ${fmtBig(digits) || (2 ** perLeg).toLocaleString('pl-PL')}.`,
    `Kolejki jednej rundy można ustawić w kolejności na ${nEven - 1}! sposobów, czyli ${factorialText(nEven - 1)}.`,
    n % 2 === 0
      ? `W rundzie z ${n} drużynami da się zejść do ${n - 2} przerw (dwa mecze z rzędu u siebie lub na wyjeździe) – i ani jednej mniej.`
      : `Przy ${n} drużynach w każdej kolejce jedna drużyna pauzuje – pauza przerywa serię meczów u siebie i na wyjeździe.`,
    `Ten terminarz to ${legs * (nEven - 1)} kolejek i ${legs * perLeg} meczów.`
  ];
  const cal = payload?.calendar;
  if (cal) {
    const euro = (cal.european_dates || []).reduce((s, e) => s + (e.dates?.length || 0), 0);
    if (euro) facts.push(`W kalendarzu jest ${euro} dni z meczami pucharów europejskich – drużyny grające w Europie potrzebują odpoczynku.`);
    const local = cal.local_events || [];
    const jubilee = local.find((l) => l.wish === 'showcase');
    if (jubilee) facts.push(`${jubilee.name}: na tę kolejkę szukamy największych hitów.`);
    else if (local.length) facts.push(`Uwzględniamy ${local.length} wydarzeń lokalnych, np. „${local[0].name}”.`);
  }
  const refs = payload?.referees?.referees?.length;
  if (refs) facts.push(`${refs} sędziów i żaden nie poprowadzi meczu drużyny ze swojego miasta.`);
  return facts;
}
