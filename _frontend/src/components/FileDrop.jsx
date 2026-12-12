import { useRef, useState } from 'react';
import { readJsonFile } from '../utils/files.js';
import { IconUpload } from './Icons.jsx';

/**
 * Pole „przeciągnij lub kliknij” dla pliku JSON. `validate(data)` -> { ok, errors } (np. api.validateData).
 * `summary(data)` -> tekst po wgraniu, np. „18 drużyn”.
 */
export default function FileDrop({ label, file, onLoad, onClear, validate, summary, required = false, compact = false }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState([]);

  async function handle(f) {
    setErrors([]);
    setBusy(true);
    try {
      const loaded = await readJsonFile(f);
      if (validate) {
        const res = await validate(loaded.data);
        if (!res.ok) { setErrors(res.errors.map((e) => e.message)); return; }
      }
      onLoad(loaded);
    } catch (e) {
      setErrors(e.errors?.length ? e.errors.map((x) => x.message) : [e.message]);
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  }

  const loaded = !!file;
  const border = loaded ? 'var(--green)' : errors.length ? 'var(--red)' : over ? 'var(--gold)' : required ? 'var(--red)' : '#D9D1CF';
  const bg = loaded ? 'var(--green-bg)' : over ? '#FFF8E6' : required ? '#FFF6F7' : '#fff';
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', gap: 8 }}>
        <button
          type="button"
          onClick={() => input.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); handle(e.dataTransfer.files?.[0]); }}
          disabled={busy}
          style={{
            flex: 1, minHeight: compact ? 40 : 48, border: `2px dashed ${border}`, borderRadius: 10, background: bg,
            display: 'flex', alignItems: 'center', gap: 10, padding: '8px 14px', textAlign: 'left', fontSize: 14, color: 'var(--ink)'
          }}
        >
          <IconUpload color="#7A1424" />
          <span>{busy ? 'Sprawdzam plik…' : loaded ? `${file.name}${summary ? `, ${summary(file.data)}` : ''}` : label}</span>
        </button>
        {loaded && onClear && (
          <button type="button" className="btn btn-sm" onClick={() => { onClear(); setErrors([]); }} aria-label={`Usuń ${file.name}`}>Usuń</button>
        )}
      </div>
      <input ref={input} type="file" accept=".json,application/json" className="visually-hidden" tabIndex={-1} onChange={(e) => handle(e.target.files?.[0])} />
      {errors.length > 0 && (
        <div className="error-box" role="alert">
          Plik ma błędy:
          <ul>{errors.slice(0, 6).map((m, i) => <li key={i}>{m}</li>)}</ul>
        </div>
      )}
    </div>
  );
}
