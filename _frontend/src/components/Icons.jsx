// Proste ikony liniowe (SVG), dekoracyjne – aria-hidden.
const base = { fill: 'none', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true };

export const IconPlus = ({ size = 24, color = 'currentColor' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M12 5v14M5 12h14" /></svg>
);
export const IconArrow = ({ size = 18, color = 'currentColor' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M5 12h14M13 6l6 6-6 6" /></svg>
);
export const IconUpload = ({ size = 20, color = 'currentColor' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M12 16V4M7 9l5-5 5 5M4 20h16" /></svg>
);
export const IconCheck = ({ size = 16, color = 'currentColor' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={2.4}><path d="M5 12l5 5 9-10" /></svg>
);
export const IconBolt = ({ size = 18, color = 'currentColor' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M13 2L4 14h7l-1 8 9-12h-7z" /></svg>
);
export const IconRefresh = ({ size = 16, color = 'currentColor' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M20 12a8 8 0 1 1-3-6.2M20 4v5h-5" /></svg>
);
export const IconSnow = ({ size = 18, color = '#3E4C59' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M12 2v20M4 6l16 12M20 6L4 18M9 3l3 3 3-3M9 21l3-3 3 3" /></svg>
);
export const IconGlobe = ({ size = 18, color = '#1D4F91' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18" /></svg>
);
export const IconTrophy = ({ size = 18, color = '#8A6500' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8" /></svg>
);
export const IconStar = ({ size = 18, color = '#B0122B' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M12 3l2.6 5.6 6 .7-4.5 4 1.3 6L12 16.4 6.6 19.3l1.3-6-4.5-4 6-.7z" /></svg>
);
export const IconPin = ({ size = 18, color = '#1E6B45' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><path d="M12 21s-7-6.5-7-11a7 7 0 0 1 14 0c0 4.5-7 11-7 11z" /><circle cx="12" cy="10" r="2.5" /></svg>
);
export const IconBlock = ({ size = 18, color = '#3A3536' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}><circle cx="12" cy="12" r="9" /><path d="M6 6l12 12" /></svg>
);
export const IconBall = ({ size = 46, color = 'currentColor' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={1.6}><circle cx="12" cy="12" r="9" /><path d="M12 7l4 3-1.5 4.5h-5L8 10z" /><path d="M12 3v4M21 10h-5M3 10h5M7 20l2.5-5.5M17 20l-2.5-5.5" /></svg>
);
