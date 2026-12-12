import { useState } from 'react';

/** Próbuje kolejnych plików z `sources`; gdy żaden nie istnieje, renderuje `fallback`. */
export default function FallbackImage({ sources, alt, fallback, style, className }) {
  const [i, setI] = useState(0);
  if (i >= sources.length) return fallback;
  return (
    <img
      key={sources[i]}
      src={sources[i]}
      alt={alt}
      className={className}
      style={{ objectFit: 'contain', ...style }}
      onError={() => setI(i + 1)}
    />
  );
}
