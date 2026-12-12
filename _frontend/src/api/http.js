import { API_URL } from './config.js';

/** Błąd z backendu: `status` HTTP i lista komunikatów `errors` ([{ file?, path?, message }]). */
export class ApiError extends Error {
  constructor(message, { status = 0, errors = [] } = {}) {
    super(message);
    this.status = status;
    this.errors = errors;
  }
}

export async function request(method, path, body, { signal } = {}) {
  let res;
  try {
    res = await fetch(API_URL + path, {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal
    });
  } catch (e) {
    if (e.name === 'AbortError') throw e;
    throw new ApiError('Brak połączenia z serwerem. Sprawdź, czy backend działa.', { status: 0 });
  }
  const text = await res.text();
  let data = null;
  if (text) {
    try { data = JSON.parse(text); } catch { data = { message: text }; }
  }
  if (!res.ok) {
    throw new ApiError(data?.message || `Błąd serwera (${res.status}).`, { status: res.status, errors: data?.errors || [] });
  }
  return data;
}
