/** Wczytuje plik JSON wybrany przez użytkownika. Zwraca { name, data } albo rzuca błąd po polsku. */
export function readJsonFile(file) {
  return new Promise((resolve, reject) => {
    if (!file) return reject(new Error('Nie wybrano pliku.'));
    if (!/\.json$/i.test(file.name)) return reject(new Error(`„${file.name}” nie jest plikiem .json.`));
    const r = new FileReader();
    r.onerror = () => reject(new Error(`Nie udało się odczytać pliku „${file.name}”.`));
    r.onload = () => {
      try { resolve({ name: file.name, data: JSON.parse(r.result) }); }
      catch (e) { reject(new Error(`„${file.name}” nie jest poprawnym JSON-em: ${e.message}`)); }
    };
    r.readAsText(file, 'utf-8');
  });
}

export function downloadText(filename, text, mime = 'application/json') {
  const blob = new Blob([text], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
