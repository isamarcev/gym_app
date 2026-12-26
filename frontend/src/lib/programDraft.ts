/**
 * Editable copy of a program: text fields stay as typed, and turn into the
 * wire shape only on save.
 */

import { newId } from "@/lib/api";
import { isLoaded, isTimed, parseCount, parseDecimal, repsRange } from "@/lib/format";
import type { Exercise, PlannedSet, Program, Session, SetKind } from "@/lib/types";

export interface SetDraft {
  key: string;
  kind: SetKind;
  load: string;
  /** "12", "8–12" or empty (open reps); seconds (minutes for cardio) for timed exercises. */
  amount: string;
  target: string;
  rest: string;
  rir: string;
}
export interface ItemDraft {
  key: string;
  variantId: string;
  rest: string;
  plannedMinutes: string;
  note: string;
  alternatives: string[];
  sets: SetDraft[];
}
export interface DayDraft {
  key: string;
  name: string;
  note: string;
  items: ItemDraft[];
}
export interface ProgramDraft {
  name: string;
  goal: string;
  startsOn: string;
  endsOn: string;
  rounds: string;
  weekly: string;
  days: DayDraft[];
}

const KEY = () => newId().replaceAll("-", "");
const RANGE = /^(\d{1,4})\s*(?:[-–—]\s*(\d{1,4}))?$/;
/** "3 × 8–12", "3x12", "2*60": sets, then reps or time. */
const QUICK = /^(\d{1,2})\s*[xх×*]\s*(\d{1,4}(?:[.,]\d+)?\s*(?:[-–—]\s*\d{1,4})?)$/i;
const MAX_SETS = 30;

export const emptyDay = (name: string): DayDraft => ({ key: KEY(), name, note: "", items: [] });

export const emptyProgram = (): ProgramDraft => ({
  name: "",
  goal: "",
  startsOn: "",
  endsOn: "",
  rounds: "",
  weekly: "3",
  days: [emptyDay("A")],
});

export function newSet(exercise: Exercise, amount: string, load = ""): SetDraft {
  return {
    key: KEY(),
    kind: exercise.mode === "cardio" ? "cardio" : "work",
    load,
    amount,
    target: "",
    rest: "",
    rir: "",
  };
}

export function newItem(exercise: Exercise): ItemDraft {
  const amount = exercise.mode === "cardio" ? "10" : exercise.mode === "timed" ? "60" : "8–12";
  const count = exercise.mode === "cardio" ? 1 : 3;
  return {
    key: KEY(),
    variantId: exercise.id,
    rest: exercise.mode === "cardio" ? "" : "90",
    plannedMinutes: "",
    note: "",
    alternatives: [],
    sets: Array.from({ length: count }, () => newSet(exercise, amount)),
  };
}

/** Parse the quick entry; null when it is not one. */
export function parseQuick(text: string): { count: number; amount: string } | null {
  const match = QUICK.exec(text.trim());
  const count = match ? Number(match[1]) : 0;
  if (!match || count < 1 || count > MAX_SETS) return null;
  return { count, amount: match[2].replace(/\s+/g, "").replace(/[-—]/, "–") };
}

const timeUnit = (exercise: Exercise) => (exercise.mode === "cardio" ? 60 : 1);

function setFromPlan(row: PlannedSet, fresh: boolean): SetDraft {
  const unit = row.kind === "cardio" ? 60 : 1;
  const range = repsRange(row);
  return {
    key: fresh ? KEY() : row.key,
    kind: row.kind,
    load: (row.loadKg ?? "").replace(".", ","),
    amount: row.seconds ? String(row.seconds / unit).replace(".", ",") : range,
    target: row.repsTarget && String(row.repsTarget) !== range ? String(row.repsTarget) : "",
    rest: row.restS === null ? "" : String(row.restS),
    rir: row.rirTarget === null ? "" : String(row.rirTarget),
  };
}

/** `fresh` issues new keys: a copy must not share them with the original. */
export function draftFromProgram(program: Program, fresh = false): ProgramDraft {
  return {
    name: fresh ? `${program.name} (копія)` : program.name,
    goal: program.goal ?? "",
    startsOn: fresh ? "" : (program.startsOn ?? ""),
    endsOn: fresh ? "" : (program.endsOn ?? ""),
    rounds: program.roundsTarget ? String(program.roundsTarget) : "",
    weekly: program.weeklyTarget ? String(program.weeklyTarget) : "",
    days: program.days.map((day) => ({
      key: fresh ? KEY() : day.key,
      name: day.name,
      note: day.note ?? "",
      items: day.items.map((item) => ({
        key: fresh ? KEY() : item.key,
        variantId: item.variantId,
        rest: item.restS === null ? "" : String(item.restS),
        plannedMinutes: item.plannedTimeS ? String(item.plannedTimeS / 60) : "",
        note: item.note ?? "",
        alternatives: item.alternatives,
        sets: item.sets.map((row) => setFromPlan(row, fresh)),
      })),
    })),
  };
}

/** What was done in a workout as the plan of a new program. */
export function draftFromSession(session: Session): ProgramDraft {
  const items = session.items.flatMap((item) => {
    const done = item.sets.filter((s) => s.actual);
    if (!done.length) return [];
    return [
      {
        key: KEY(),
        variantId: item.variantId,
        rest: item.restS === null ? "" : String(item.restS),
        plannedMinutes: "",
        note: "",
        alternatives: [],
        sets: done.map((s) => ({
          key: KEY(),
          kind: s.kind,
          load: (s.actual!.loadKg ?? "").replace(".", ","),
          amount: String(
            s.actual!.seconds
              ? s.actual!.seconds / (item.mode === "cardio" ? 60 : 1)
              : (s.actual!.reps ?? ""),
          ).replace(".", ","),
          target: "",
          rest: "",
          rir: "",
        })),
      },
    ];
  });
  return {
    ...emptyProgram(),
    name: `За тренуванням ${session.name}`,
    days: [{ ...emptyDay(session.name), items }],
  };
}

export function copyDay(day: DayDraft): DayDraft {
  return {
    ...day,
    key: KEY(),
    name: `${day.name} (копія)`,
    items: day.items.map((item) => ({
      ...item,
      key: KEY(),
      sets: item.sets.map((row) => ({ ...row, key: KEY() })),
    })),
  };
}

export const copySet = (row: SetDraft): SetDraft => ({ ...row, key: KEY() });

const COPY_KEY = "gymlog.program-copy";
export function saveCopy(draft: ProgramDraft): void {
  sessionStorage.setItem(COPY_KEY, JSON.stringify(draft));
}
export function takeCopy(): ProgramDraft | null {
  try {
    return JSON.parse(sessionStorage.getItem(COPY_KEY) ?? "null") as ProgramDraft | null;
  } catch {
    return null;
  }
}

/** Names the place, so that the owner does not have to hunt for the field. */
export class DraftError extends Error {
  constructor(
    message: string,
    public readonly dayKey?: string,
    public readonly itemKey?: string,
  ) {
    super(message);
  }
}

function count(text: string, label: string, where: string): number | null {
  if (!text.trim()) return null;
  const value = parseCount(text);
  if (value === null) throw new DraftError(`${where}: ${label} — ціле число більше за нуль`);
  return value;
}

function rest(text: string, where: string): number | null {
  if (!text.trim()) return null;
  if (!/^\d{1,4}$/.test(text.trim()) || Number(text) > 3600)
    throw new DraftError(`${where}: відпочинок — секунди від 0 до 3600`);
  return Number(text);
}

function toWireSet(row: SetDraft, exercise: Exercise, where: string) {
  const base = {
    key: row.key,
    kind: row.kind,
    loadKg: null as string | null,
    repsMin: null as number | null,
    repsMax: null as number | null,
    repsTarget: null as number | null,
    seconds: null as number | null,
    restS: rest(row.rest, where),
    rirTarget: null as number | null,
  };
  if (isLoaded(exercise.mode) && row.load.trim()) {
    base.loadKg = parseDecimal(row.load);
    if (base.loadKg === null) throw new DraftError(`${where}: вага має бути числом`);
  }
  if (isTimed(exercise.mode)) {
    const value = parseDecimal(row.amount);
    const total = value ? Math.round(Number(value) * timeUnit(exercise)) : 0;
    if (total <= 0) throw new DraftError(`${where}: вкажіть час`);
    return { ...base, seconds: total };
  }
  if (row.rir.trim()) {
    if (!/^\d{1,2}$/.test(row.rir.trim()) || Number(row.rir) > 10)
      throw new DraftError(`${where}: запас повторів — від 0 до 10`);
    base.rirTarget = Number(row.rir);
  }
  const target = count(row.target, "ціль", where);
  if (!row.amount.trim()) {
    if (target !== null) throw new DraftError(`${where}: до цілі додайте повтори — «12» або «8–12»`);
    return base;
  }
  const range = RANGE.exec(row.amount.trim());
  if (!range) throw new DraftError(`${where}: повтори — «12», «8–12» або порожньо`);
  const low = Number(range[1]);
  const high = Number(range[2] ?? range[1]);
  if (low < 1 || low > high) throw new DraftError(`${where}: перевірте діапазон повторів`);
  if (target !== null && (target < low || target > high))
    throw new DraftError(`${where}: ціль має бути в межах ${low}–${high}`);
  return {
    ...base,
    repsMin: low,
    repsMax: high,
    repsTarget: target ?? (low === high ? low : null),
  };
}

/** Wire body of a program; throws `DraftError` at the first wrong field. */
export function toWire(draft: ProgramDraft, exercises: Map<string, Exercise>) {
  if (!draft.name.trim()) throw new DraftError("Дайте програмі назву");
  if (draft.startsOn && draft.endsOn && draft.endsOn < draft.startsOn)
    throw new DraftError("Дата кінця раніша за дату початку");
  return {
    name: draft.name.trim(),
    goal: draft.goal.trim() || null,
    startsOn: draft.startsOn || null,
    endsOn: draft.endsOn || null,
    roundsTarget: count(draft.rounds, "кількість кіл", "Програма"),
    weeklyTarget: count(draft.weekly, "занять на тиждень", "Програма"),
    days: draft.days.map((day) => {
      if (!day.name.trim()) throw new DraftError("Дайте назву кожному дню", day.key);
      if (!day.items.length)
        throw new DraftError(`День «${day.name}»: додайте хоча б одну вправу`, day.key);
      return {
        key: day.key,
        name: day.name.trim(),
        note: day.note.trim() || null,
        items: day.items.map((item) => {
          const exercise = exercises.get(item.variantId);
          if (!exercise) throw new DraftError("Невідома вправа", day.key, item.key);
          const place = `${day.name}, ${exercise.name}`;
          try {
            const planned = parseDecimal(item.plannedMinutes);
            if (item.plannedMinutes.trim() && !Number(planned))
              throw new DraftError(`${place}: плановий час — хвилини`);
            return {
              key: item.key,
              variantId: item.variantId,
              restS: rest(item.rest, place),
              plannedTimeS: planned ? Math.round(Number(planned) * 60) : null,
              note: item.note.trim() || null,
              alternatives: item.alternatives,
              sets: item.sets.map((row, i) => toWireSet(row, exercise, `${place}, рядок ${i + 1}`)),
            };
          } catch (cause) {
            if (cause instanceof DraftError)
              throw new DraftError(cause.message, day.key, item.key);
            throw cause;
          }
        }),
      };
    }),
  };
}
