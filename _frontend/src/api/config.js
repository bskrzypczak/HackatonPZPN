// Konfiguracja połączenia z backendem (zmienne Vite, plik .env – zob. .env.example).
export const API_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');
export const USE_MOCK = !API_URL || String(import.meta.env.VITE_USE_MOCK).toLowerCase() === 'true';
export const POLL_INTERVAL_MS = 1000;
