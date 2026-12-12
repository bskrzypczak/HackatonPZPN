import { useEffect, useRef } from 'react';

/** Okno dialogowe z przyciemnionym tłem. Zamykanie: Escape albo klik w tło. */
export default function Modal({ title, eyebrow, onClose, children, footer, width = 640 }) {
  const ref = useRef(null);
  useEffect(() => {
    ref.current?.focus();
    const onKey = (e) => { if (e.key === 'Escape' && onClose) onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div
      onMouseDown={(e) => { if (e.target === e.currentTarget && onClose) onClose(); }}
      style={{ position: 'fixed', inset: 0, background: 'rgba(29,12,16,0.62)', zIndex: 50, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 }}
    >
      <section
        ref={ref}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        style={{ width: '100%', maxWidth: width, maxHeight: '90vh', overflow: 'auto', background: '#fff', borderRadius: 20, boxShadow: '0 30px 80px rgba(0,0,0,0.35)', animation: 'fade-in .2s ease' }}
      >
        <div style={{ background: 'var(--bordo)', padding: '24px 28px', borderBottom: '4px solid var(--gold)' }}>
          {eyebrow && <div style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.12em', textTransform: 'uppercase', color: 'var(--gold-light)', marginBottom: 4 }}>{eyebrow}</div>}
          <h2 style={{ fontSize: 26, color: '#fff', lineHeight: 1.15 }}>{title}</h2>
        </div>
        <div style={{ padding: '8px 28px 20px' }}>{children}</div>
        {footer && (
          <div style={{ padding: '20px 28px 28px', display: 'flex', justifyContent: 'space-between', gap: 12, background: 'var(--bg)', borderTop: '1px solid var(--line-soft)' }}>
            {footer}
          </div>
        )}
      </section>
    </div>
  );
}
