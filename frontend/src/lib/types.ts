/**
 * Wire types of the backend API.
 *
 * Shapes mirror `backend/src/gymlog/presentation/controllers/api/v1/fields.py`
 * field-for-field: this file changes together with the DTOs. Weights and
 * circumferences are decimal strings (kg, cm), never numbers.
 */

export type LoadMode =
  | "bar_total"
  | "plates_only"
  | "pair_each"
  | "machine"
  | "assistance"
  | "bodyweight"
  | "timed"
  | "cardio";
export type CountMode = "simultaneous" | "per_side";
export type SetKind = "warmup" | "work" | "cardio";
export type SetStatus = "pending" | "done" | "skipped" | "replaced";

export interface Me {
  id: string;
  fullName: string;
  timezone: string;
  settings: { timer_enabled: boolean; default_rest_s: number };
  csrfToken: string;
}

export interface Exercise {
  id: string;
  name: string;
  mode: LoadMode;
  countMode: CountMode;
  equipmentKey: string;
  muscleGroup: string;
  stepKg: string;
  aliases: string[];
  archived: boolean;
  isCustom: boolean;
}

export interface PlannedSet {
  key: string;
  kind: SetKind;
  loadKg: string | null;
  repsMin: number | null;
  repsMax: number | null;
  repsTarget: number | null;
  seconds: number | null;
  restS: number | null;
  rirTarget: number | null;
}

export interface Result {
  loadKg: string | null;
  loadUnknown: boolean;
  reps: number | null;
  seconds: number | null;
  rir: number | null;
  loadSource?: string | null;
  repsSource?: string | null;
}
export type KindResult = Result & { kind: SetKind };

export interface SessionSet {
  id: string;
  position: number;
  kind: SetKind;
  status: SetStatus;
  planned: PlannedSet | null;
  draft: Result | null;
  actual: Result | null;
  confirmedAt: string | null;
}

export interface SessionItem {
  id: string;
  variantId: string;
  name: string;
  mode: LoadMode;
  countMode: CountMode;
  equipmentKey: string;
  stepKg: string;
  position: number;
  restS: number | null;
  note: string | null;
  planNote: string | null;
  alternatives: string[];
  templateItemKey: string | null;
  replacesItemId: string | null;
  previous: { sessionId: string; date: string; sets: KindResult[] } | null;
  sets: SessionSet[];
}

export interface SessionHeader {
  id: string;
  version: number;
  status: "active" | "finished" | "canceled";
  source: "app" | "import";
  name: string;
  programId: string | null;
  programName: string | null;
  revisionNo: number | null;
  dayKey: string | null;
  localDate: string;
  startedAt: string;
  endedAt: string | null;
  durationS: number | null;
  note: string | null;
  wellbeing: number | null;
  kneeNote: string | null;
  exerciseNames: string[];
  summary: {
    workSets: number;
    cardioSeconds: number;
    plannedSets: number;
    plannedDone: number;
    inRange: number;
    extraSets: number;
    substitutedSets: number;
  };
}
export interface Session extends SessionHeader {
  items: SessionItem[];
}

export interface TemplateItem {
  key: string;
  variantId: string;
  restS: number | null;
  plannedTimeS: number | null;
  note: string | null;
  alternatives: string[];
  sets: PlannedSet[];
}
export interface TemplateDay {
  key: string;
  name: string;
  note: string | null;
  estimatedSeconds: number;
  items: TemplateItem[];
}
export interface ProgramSummary {
  id: string;
  name: string;
  state: "draft" | "active" | "archived";
  revisionNo: number;
  currentRound: number;
  goal: string | null;
  startsOn: string | null;
  endsOn: string | null;
  roundsTarget: number | null;
  weeklyTarget: number | null;
  dayNames: string[];
}
export interface Program extends ProgramSummary {
  days: TemplateDay[];
}

export interface DaySlot {
  id: string;
  dayKey: string;
  dayName: string;
  position: number;
  status: "pending" | "done" | "skipped";
  sessionId: string | null;
  exerciseCount: number;
  setCount: number;
  estimatedSeconds: number;
  note: string | null;
}
export interface Today {
  date: string;
  activeSession: SessionHeader | null;
  program: ProgramSummary | null;
  nextSlot: DaySlot | null;
  availableDays: DaySlot[];
  roundComplete: boolean;
  weeklySummary: {
    start: string;
    sessions: number;
    target: number | null;
    workSets: number;
    cardioSeconds: number;
  };
}

export interface HistoryPage {
  items: SessionHeader[];
  nextCursor: string | null;
}

export interface WeeklyStats {
  target: number | null;
  weeks: { start: string; sessions: number; workSets: number; cardioSeconds: number }[];
}
export interface ExercisePoint {
  sessionId: string;
  date: string;
  bestLoadKg: string | null;
  bestReps: number | null;
  totalSeconds: number | null;
  volumeKg: string | null;
  volumeCounted: number;
  volumeTotal: number;
  sets: KindResult[];
}
export interface ExerciseStats {
  exercise: Exercise;
  points: ExercisePoint[];
}
export interface ComparisonCell {
  plan: PlannedSet[];
  restS: number | null;
  plannedTimeS: number | null;
  sets: KindResult[];
}
export interface Comparison {
  columns: {
    sessionId: string;
    date: string;
    name: string;
    revisionNo: number | null;
    plannedSets: number;
    plannedDone: number;
    inRange: number;
  }[];
  rows: {
    variantId: string;
    name: string;
    mode: LoadMode;
    countMode: CountMode;
    cells: Record<string, ComparisonCell>;
  }[];
}
export interface Measurements {
  items: { date: string; metric: string; value: string; unit: "kg" | "cm"; note: string | null }[];
  massAverage: { date: string; averageKg: string; days: number }[];
}

export interface ImportRow {
  fingerprint: string;
  sheet: string;
  cell: string;
  raw: string;
  dateRaw: string;
  day: number;
  month: number;
  year: number | null;
  exerciseName: string;
  sets: {
    loadG: number | null;
    reps: number | null;
    seconds: number | null;
    inherited: boolean;
    warmup: boolean;
    rir: number | null;
  }[];
  issues: string[];
  /** Workout of a journal; empty when the file has only dates. */
  sessionKey: string;
  note: string | null;
  alreadyImported: boolean;
}
export interface ImportBatch {
  id: string;
  filename: string;
  status: "preview" | "applied" | "reverted";
  rows: ImportRow[];
  measurements: { sheet: string; cell: string; raw: string; dateRaw: string; metricKey: string; year: number | null }[];
  skipped: { sheet: string; cell?: string; raw?: string; reason: string }[];
  exercises: { name: string; variantId: string | null }[];
  sessions: { key: string; name: string; durationS: number | null; note: string | null }[];
  result: {
    sessions: number;
    measurements: number;
    leftOut: { cell: string; raw: string; reason: string }[];
  } | null;
}

/** Values the client sends for a row: no sources, those are server hints. */
export interface ResultInput {
  loadKg: string | null;
  loadUnknown: boolean;
  reps: number | null;
  seconds: number | null;
  rir: number | null;
}

/** Events of a workout; names and fields mirror `sessions.py`. */
export type SessionEvent =
  | { type: "edit_draft"; setId: string; draft: ResultInput }
  | { type: "confirm_set"; setId: string; actual: ResultInput }
  | { type: "undo_set"; setId: string }
  | { type: "skip_set"; setId: string }
  | { type: "add_set"; itemId: string; setId: string; kind: SetKind; draft: ResultInput }
  | { type: "add_item"; itemId: string; variantId: string; setIds: string[] }
  | { type: "replace_item"; itemId: string; newItemId: string; variantId: string; setIds: string[] }
  | { type: "reorder_items"; itemIds: string[] }
  | { type: "edit_note"; itemId: string | null; note: string | null }
  | {
      type: "finish";
      skipRemaining: boolean;
      note: string | null;
      wellbeing: number | null;
      kneeNote: string | null;
    }
  | { type: "cancel" }
  | { type: "correct_result"; setId: string; actual: ResultInput; reason: string };
