/** Text and number formatting; the interface is Ukrainian. */

import type {
  CountMode,
  KindResult,
  LoadMode,
  PlannedSet,
  Result,
  ResultInput,
} from "@/lib/types";

export const MODE_LABEL: Record<LoadMode, string> = {
  bar_total: "Загальна вага",
  plates_only: "Лише млинці, без грифа",
  pair_each: "Вага однієї гантелі з двох",
  machine: "Вага на тренажері",
  assistance: "Противага, менше — важче",
  bodyweight: "Власна вага",
  timed: "На час",
  cardio: "Кардіо, час",
};

export const LOAD_UNIT: Record<LoadMode, string> = {
  bar_total: "кг",
  plates_only: "кг млинців",
  pair_each: "кг кожна",
  machine: "кг",
  assistance: "кг допомоги",
  bodyweight: "",
  timed: "",
  cardio: "",
};

export const GROUP_LABEL: Record<string, string> = {
  chest: "Груди",
  back: "Спина",
  legs: "Ноги",
  glutes: "Сідниці",
  shoulders: "Плечі",
  biceps: "Біцепс",
  triceps: "Трицепс",
  core: "Прес",
  cardio: "Кардіо",
  full_body: "Все тіло",
  other: "Інше",
};

export const EQUIPMENT_LABEL: Record<string, string> = {
  barbell: "Штанга",
  ez_bar: "EZ-гриф",
  dumbbell: "Гантелі",
  kettlebell: "Гиря",
  machine: "Тренажер",
  cable: "Блок",
  smith: "Сміт",
  bodyweight: "Без обладнання",
  band: "Гумка",
  trap_bar: "Трап-гриф",
  cardio: "Кардіотренажер",
  other: "Інше",
};

export const isTimed = (mode: LoadMode): boolean => mode === "timed" || mode === "cardio";
export const isLoaded = (mode: LoadMode): boolean =>
  !isTimed(mode) && mode !== "bodyweight";

/** "62.5" → "62,5". */
export function kg(value: string | null | undefined): string {
  return value ? value.replace(".", ",") : "—";
}

/** Typed text → wire decimal, or null when it is not a number. */
export function parseDecimal(text: string): string | null {
  const value = text.trim().replace(",", ".");
  if (!/^\d+(\.\d{1,3})?$/.test(value)) return null;
  return value.replace(/^0+(?=\d)/, "").replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
}

export function parseCount(text: string): number | null {
  const value = text.trim();
  return /^\d{1,5}$/.test(value) && Number(value) > 0 ? Number(value) : null;
}

/** Change a decimal string by a step without binary rounding. */
export function stepDecimal(value: string | null, step: string, sign: 1 | -1): string {
  const grams = (text: string) => Math.round(Number(text) * 1000);
  const next = Math.max(0, grams(value ?? "0") + sign * grams(step));
  return String(next / 1000);
}

/** 600 → "10 хв", 150 → "2:30", 90 → "90 с": short times are typed in seconds. */
export function seconds(total: number | null | undefined): string {
  if (!total) return "—";
  if (total <= 120) return `${total} с`;
  const rest = total % 60;
  return rest ? `${Math.floor(total / 60)}:${String(rest).padStart(2, "0")}` : `${total / 60} хв`;
}

export function clock(total: number): string {
  const value = Math.max(0, Math.ceil(total));
  const hours = Math.floor(value / 3600);
  const tail = [Math.floor((value % 3600) / 60), value % 60]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
  return hours ? `${hours}:${tail}` : tail;
}

export function minutes(total: number): string {
  return `${Math.max(1, Math.round(total / 60))} хв`;
}

/** "65×12", "×15", "60 с"; a warm-up is marked. */
export function resultText(result: Result | ResultInput | KindResult): string {
  const mark = "kind" in result && result.kind === "warmup" ? "Р " : "";
  if (result.seconds) return mark + seconds(result.seconds);
  if (!result.reps) return "—";
  if (result.loadUnknown) return `${mark}?×${result.reps}`;
  return `${mark}${result.loadKg === null ? "" : kg(result.loadKg)}×${result.reps}`;
}

export function resultsText(results: (Result | KindResult)[]): string {
  return results.length ? results.map(resultText).join(" · ") : "—";
}

export function repsRange(row: Pick<PlannedSet, "repsMin" | "repsMax" | "repsTarget">): string {
  if (row.repsMin && row.repsMax && row.repsMin !== row.repsMax)
    return `${row.repsMin}–${row.repsMax}`;
  const only = row.repsMax ?? row.repsMin ?? row.repsTarget;
  return only ? String(only) : "";
}

/** "65×8–12", "8–12", "60 с". */
export function plannedText(row: PlannedSet): string {
  if (row.seconds) return seconds(row.seconds);
  const reps = repsRange(row);
  if (!row.loadKg) return reps || "—";
  return `${kg(row.loadKg)}×${reps || "?"}`;
}

/** Whole plan of an exercise: "3 × 65×12", or every row when they differ. */
export function planText(rows: PlannedSet[]): string {
  const work = rows.filter((r) => r.kind !== "warmup").map(plannedText);
  if (!work.length) return "—";
  return work.every((t) => t === work[0]) ? `${work.length} × (${work[0]})` : work.join(" · ");
}

export function countLabel(mode: LoadMode, count: CountMode): string {
  if (isTimed(mode)) return count === "per_side" ? "час на сторону" : "час";
  return count === "per_side" ? "повт. на сторону" : "повт.";
}

const DAY = new Intl.DateTimeFormat("uk", { day: "numeric", month: "short" });
const LONG = new Intl.DateTimeFormat("uk", { weekday: "short", day: "numeric", month: "long" });

/** Calendar dates are plain strings: parse them as local, never as UTC. */
export function localDate(iso: string): Date {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day);
}
export const shortDate = (iso: string): string => DAY.format(localDate(iso));
export const longDate = (iso: string): string => LONG.format(localDate(iso));

export function isoDate(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function daysAgo(count: number): string {
  const date = new Date();
  date.setDate(date.getDate() - count);
  return isoDate(date);
}

/** Ukrainian plural: 1 підхід, 2 підходи, 5 підходів. */
export function plural(count: number, one: string, few: string, many: string): string {
  const tail = count % 10;
  const teens = count % 100;
  const form =
    tail === 1 && teens !== 11
      ? one
      : tail >= 2 && tail <= 4 && (teens < 12 || teens > 14)
        ? few
        : many;
  return `${count} ${form}`;
}
export const setsCount = (n: number): string => plural(n, "підхід", "підходи", "підходів");
export const exercisesCount = (n: number): string => plural(n, "вправа", "вправи", "вправ");
