/** Synthetic data for the /dev/screens gallery; never imported by the app. */

import type { PlannedSet, Session, SessionItem, SessionSet, Today } from "@/lib/types";

const plan = (key: string, loadKg: string, reps: number): PlannedSet => ({
  key,
  kind: "work",
  loadKg,
  repsMin: reps,
  repsMax: reps,
  repsTarget: reps,
  seconds: null,
  restS: null,
  rirTarget: null,
});

const row = (id: string, position: number, done: number | null): SessionSet => ({
  id,
  position,
  kind: "work",
  status: done === null ? "pending" : "done",
  planned: plan(`p-${id}`, "65", 12),
  draft: {
    loadKg: "65",
    loadUnknown: false,
    reps: 12,
    seconds: null,
    rir: null,
    loadSource: "plan",
    repsSource: "plan",
  },
  actual:
    done === null ? null : { loadKg: "65", loadUnknown: false, reps: done, seconds: null, rir: null },
  confirmedAt: null,
});

const item = (id: string, name: string, position: number, done: (number | null)[]): SessionItem => ({
  id,
  variantId: `v-${id}`,
  name,
  mode: "bar_total",
  countMode: "simultaneous",
  equipmentKey: "barbell",
  stepKg: "2.5",
  position,
  restS: 90,
  note: null,
  planNote: null,
  alternatives: [],
  templateItemKey: `t-${id}`,
  replacesItemId: null,
  previous: {
    sessionId: "s-0",
    date: "2026-12-21",
    sets: [12, 10, 8].map((reps) => ({
      kind: "work" as const,
      loadKg: "65",
      loadUnknown: false,
      reps,
      seconds: null,
      rir: null,
    })),
  },
  sets: done.map((reps, i) => row(`${id}-${i}`, i, reps)),
});

export const SESSION: Session = {
  id: "s-1",
  version: 3,
  status: "active",
  source: "app",
  name: "A",
  programId: "p-1",
  programName: "Full Body",
  revisionNo: 1,
  dayKey: "d-1",
  localDate: "2026-12-26",
  startedAt: "2026-12-26T10:00:00Z",
  endedAt: null,
  durationS: null,
  note: null,
  wellbeing: null,
  kneeNote: null,
  exerciseNames: ["Присідання зі штангою", "Жим лежачи"],
  summary: {
    workSets: 4,
    cardioSeconds: 0,
    plannedSets: 6,
    plannedDone: 4,
    inRange: 3,
    extraSets: 0,
    substitutedSets: 0,
  },
  items: [
    item("squat", "Присідання зі штангою", 0, [12, 12, 12]),
    item("bench", "Жим лежачи", 1, [10, null, null]),
  ],
};

export const TODAY: Today = {
  date: "2026-12-26",
  activeSession: null,
  program: {
    id: "p-1",
    name: "Full Body",
    state: "active",
    revisionNo: 1,
    currentRound: 2,
    goal: null,
    startsOn: null,
    endsOn: null,
    roundsTarget: 8,
    weeklyTarget: 3,
    dayNames: ["A", "B"],
  },
  nextSlot: null,
  availableDays: ["A", "B"].map((dayName, position) => ({
    id: `slot-${dayName}`,
    dayKey: `d-${dayName}`,
    dayName,
    position,
    status: position === 0 ? ("done" as const) : ("pending" as const),
    sessionId: position === 0 ? "s-0" : null,
    exerciseCount: 5,
    setCount: 14,
    estimatedSeconds: 2700,
    note: null,
  })),
  roundComplete: false,
  weeklySummary: { start: "2026-12-21", sessions: 2, target: 3, workSets: 31, cardioSeconds: 600 },
};
TODAY.nextSlot = TODAY.availableDays[1];
