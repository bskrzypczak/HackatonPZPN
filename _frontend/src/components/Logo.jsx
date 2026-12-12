import FallbackImage from './FallbackImage.jsx';
import { LOGO_SOURCES } from '../config/assets.js';

export default function Logo({ size = 60 }) {
  const fallback = (
    <div
      aria-label="Logo PZPN"
      style={{
        width: size, height: size, borderRadius: 8, background: 'rgba(255,255,255,0.12)',
        color: 'var(--gold-light)', fontSize: 10, display: 'flex', alignItems: 'center',
        justifyContent: 'center', textAlign: 'center'
      }}
    >
      Logo PZPN
    </div>
  );
  return <FallbackImage sources={LOGO_SOURCES} alt="PZPN" fallback={fallback} style={{ width: size, height: size }} />;
}
