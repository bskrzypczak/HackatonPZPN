import FallbackImage from './FallbackImage.jsx';
import { crestSources, teamStyle } from '../config/assets.js';

/** Herb drużyny: plik z public/assets/crests albo zastępczy znak (skrót w barwach klubu). */
export default function Crest({ team, size = 32 }) {
  const s = teamStyle(team);
  const border = Math.max(2, Math.round(size / 11));
  const fallback = (
    <span
      title={team}
      aria-label={team}
      style={{
        width: size, height: size, borderRadius: '50%', background: s.c1, border: `${border}px solid ${s.c2}`,
        color: s.tx, fontSize: Math.max(9, Math.round(size * 0.3)), fontWeight: 800, display: 'inline-flex',
        alignItems: 'center', justifyContent: 'center', flexShrink: 0, boxShadow: '0 0 0 1px rgba(0,0,0,0.08)'
      }}
    >
      {s.code}
    </span>
  );
  return <FallbackImage sources={crestSources(team)} alt={team} fallback={fallback} style={{ width: size, height: size, flexShrink: 0 }} />;
}
