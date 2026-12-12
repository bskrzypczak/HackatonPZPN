import { createContext, useContext, useMemo, useState } from 'react';
import sampleCalendar from '../mock/sample/calendar.json';
import sampleTimeslots from '../mock/sample/timeslots.json';
import { slotsFromTimeslots, timeslotOptions } from '../utils/timeslots.js';

const Ctx = createContext(null);

export const COMPETITIONS = [
  { id: 'ekstraklasa', name: 'PKO BP Ekstraklasa', season: '2026/27', teams: 18, legs: 2 },
  { id: '1liga', name: 'Betclic 1. Liga', season: '2026/27', teams: 18, legs: 2 },
  { id: '2liga', name: 'Betclic 2. Liga', season: '2026/27', teams: 18, legs: 2 },
  { id: 'puchar', name: 'STS Puchar Polski', season: '2026/27', teams: null, legs: 1 },
  { id: 'nizsze', name: 'Niższe ligi', season: '2026/27', teams: null, legs: 2 }
];

/** Domyślny stan kreatora: dane przykładowe Ekstraklasy (kalendarz i godziny), bez plików użytkownika. */
export function initialPlanner() {
  return {
    mode: 'pro',
    competition: 'ekstraklasa',
    teamsFile: null,      // { name, data } – wgrany teams.json
    refereesFile: null,   // { name, data } – wgrany referees.json
    calendar: sampleCalendar,
    calendarFileName: null,
    slots: slotsFromTimeslots(sampleTimeslots),
    winterMonths: sampleTimeslots.winter_months || [],
    slotOptions: timeslotOptions(sampleTimeslots), // ustawienia z timeslots.json poza listą slotów
    customBlocked: {}     // 'YYYY-MM-DD' -> true (dni zablokowane ręcznie w kalendarzu)
  };
}

export function AppStateProvider({ children }) {
  const [planner, setPlanner] = useState(initialPlanner);
  const [lastPayload, setLastPayload] = useState(null); // ostatnio wysłane zadanie (do „Generuj ponownie”)
  const [result, setResult] = useState(null);           // ostatni wynik z backendu
  const [reportResult, setReportResult] = useState(null); // terminarz, z którego robimy raport
  const value = useMemo(() => ({
    planner,
    updatePlanner: (patch) => setPlanner((p) => ({ ...p, ...(typeof patch === 'function' ? patch(p) : patch) })),
    resetPlanner: () => setPlanner(initialPlanner()),
    lastPayload, setLastPayload, result, setResult, reportResult, setReportResult
  }), [planner, lastPayload, result, reportResult]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAppState() {
  const v = useContext(Ctx);
  if (!v) throw new Error('useAppState poza AppStateProvider');
  return v;
}
