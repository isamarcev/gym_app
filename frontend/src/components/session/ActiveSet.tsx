"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Icon } from "@/components/ui/icons";
import { cn } from "@/lib/cn";
import {
  countLabel,
  isLoaded,
  isTimed,
  kg,
  LOAD_UNIT,
  parseCount,
  parseDecimal,
  plannedText,
  stepDecimal,
} from "@/lib/format";
import type { Result, ResultInput, SessionItem, SessionSet } from "@/lib/types";

const DRAFT_DELAY_MS = 1200;
/** A longer unit leaves no room for where the value came from. */
const MAX_UNIT = 12;
const RIR = [0, 1, 2, 3, 4, 5];
const SOURCE: Record<string, string> = {
  plan: "з плану",
  previous: "як минулого разу",
  range_top: "верх діапазону",
};

interface Fields {
  load: string;
  unknown: boolean;
  amount: string;
  rir: number | null;
}

/** Cardio is typed in minutes, holds in seconds: phone keypads have no colon. */
const unitSeconds = (item: SessionItem) => (item.mode === "cardio" ? 60 : 1);

function toFields(item: SessionItem, result: Result | null): Fields {
  const time = result?.seconds ? String(result.seconds / unitSeconds(item)) : "";
  return {
    load: (result?.loadKg ?? "").replace(".", ","),
    unknown: result?.loadUnknown ?? false,
    amount: isTimed(item.mode)
      ? time.replace(".", ",")
      : result?.reps
        ? String(result.reps)
        : "",
    rir: result?.rir ?? null,
  };
}

function toResult(item: SessionItem, fields: Fields): ResultInput {
  const timed = isTimed(item.mode);
  const time = parseDecimal(fields.amount);
  return {
    loadKg: isLoaded(item.mode) && !fields.unknown ? parseDecimal(fields.load) : null,
    loadUnknown: isLoaded(item.mode) && fields.unknown,
    reps: timed ? null : parseCount(fields.amount),
    seconds: timed && time ? Math.round(Number(time) * unitSeconds(item)) || null : null,
    rir: fields.rir,
  };
}

function problem(item: SessionItem, result: ResultInput): string | null {
  if (isLoaded(item.mode) && !result.loadUnknown && result.loadKg === null)
    return "Вкажіть вагу або позначте її як невідому";
  if (isTimed(item.mode)) return result.seconds ? null : "Вкажіть час";
  return result.reps ? null : "Вкажіть кількість повторів";
}

const sameValues = (a: ResultInput, b: Result | null) =>
  a.loadKg === (b?.loadKg ?? null) &&
  a.loadUnknown === (b?.loadUnknown ?? false) &&
  a.reps === (b?.reps ?? null) &&
  a.seconds === (b?.seconds ?? null) &&
  a.rir === (b?.rir ?? null);

/** The set to do now: big numbers, thumb-sized steps, one button to confirm. */
export function ActiveSet({
  item,
  row,
  label,
  neighbour,
  onDraft,
  onConfirm,
  onSkip,
}: {
  item: SessionItem;
  row: SessionSet;
  label: string;
  /** The last done row of this card: offered, never filled in by itself. */
  neighbour: Result | null;
  onDraft: (draft: ResultInput) => void;
  onConfirm: (actual: ResultInput) => void;
  onSkip: () => void;
}) {
  const [fields, setFields] = useState(() => toFields(item, row.draft));
  const [error, setError] = useState<string | null>(null);
  const [showRir, setShowRir] = useState(row.draft?.rir != null || row.planned?.rirTarget != null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef({ item, fields, draft: row.draft, onDraft });
  latest.current = { item, fields, draft: row.draft, onDraft };

  const flush = useCallback(() => {
    if (!timer.current) return;
    clearTimeout(timer.current);
    timer.current = null;
    const { item: card, fields: typed, draft, onDraft: save } = latest.current;
    const next = toResult(card, typed);
    if (!sameValues(next, draft)) save(next);
  }, []);
  // Leaving the row or the app must not lose what was typed.
  useEffect(() => {
    document.addEventListener("visibilitychange", flush);
    return () => {
      document.removeEventListener("visibilitychange", flush);
      flush();
    };
  }, [flush]);

  // A change that did not come from these fields ("as last time") replaces them.
  const signature = JSON.stringify(row.draft);
  useEffect(() => {
    const { item: card, fields: typed, draft } = latest.current;
    if (!timer.current && !sameValues(toResult(card, typed), draft)) {
      setFields(toFields(card, draft));
    }
  }, [signature]);

  function change(patch: Partial<Fields>) {
    setError(null);
    setFields((old) => ({ ...old, ...patch }));
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(flush, DRAFT_DELAY_MS);
  }

  function confirm() {
    const result = toResult(item, fields);
    const wrong = problem(item, result);
    if (wrong) return setError(wrong);
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    onConfirm(result);
  }

  const timed = isTimed(item.mode);
  const amountStep = item.mode === "timed" ? 5 : 1;
  const amountUnit = timed
    ? item.mode === "cardio"
      ? "хв"
      : item.countMode === "per_side"
        ? "с на сторону"
        : "с"
    : countLabel(item.mode, item.countMode);
  const stepAmount = (sign: 1 | -1) => {
    const next = stepDecimal(parseDecimal(fields.amount), String(amountStep), sign);
    change({ amount: next === "0" ? "" : next.replace(".", ",") });
  };

  return (
    <div className="flex flex-col gap-2 rounded-card border-2 border-primary p-3">
      <div className="flex min-h-6 items-baseline justify-between gap-2 text-note">
        <span className="font-semibold">{label}</span>
        {row.planned && <span className="text-muted">План {plannedText(row.planned)}</span>}
      </div>
      {isLoaded(item.mode) &&
        (fields.unknown ? (
          <button
            type="button"
            onClick={() => change({ unknown: false })}
            className="min-h-14 rounded-field bg-surface px-3 text-copy"
          >
            Вага невідома. Вказати
          </button>
        ) : (
          <Stepper
            name={`${label}, вага`}
            value={fields.load}
            unit={LOAD_UNIT[item.mode]}
            source={sameSource(fields.load, row.draft?.loadKg) ? row.draft?.loadSource : null}
            inputMode="decimal"
            onChange={(load) => change({ load })}
            onStep={(sign) =>
              change({
                load: stepDecimal(parseDecimal(fields.load), item.stepKg, sign).replace(".", ","),
              })
            }
          />
        ))}
      <Stepper
        name={`${label}, ${timed ? "час" : "повтори"}`}
        value={fields.amount}
        unit={amountUnit}
        source={
          fields.amount === toFields(item, row.draft).amount ? row.draft?.repsSource : null
        }
        inputMode={item.mode === "cardio" ? "decimal" : "numeric"}
        onChange={(amount) => change({ amount })}
        onStep={stepAmount}
      />
      {neighbour?.loadKg && isLoaded(item.mode) && !fields.unknown && !fields.load && (
        <button
          type="button"
          onClick={() => change({ load: kg(neighbour.loadKg) })}
          className="min-h-11 rounded-field border border-line px-3 text-copy font-semibold"
        >
          Взяти {kg(neighbour.loadKg)} кг, як у попередньому підході
        </button>
      )}
      {showRir && (
        <div role="group" aria-label="Повтори в запасі" className="flex items-center gap-1">
          <span className="w-16 flex-none text-mini leading-tight text-muted">Повторів у запасі</span>
          {RIR.map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={fields.rir === value}
              onClick={() => change({ rir: fields.rir === value ? null : value })}
              className={cn(
                "min-h-11 min-w-0 flex-1 rounded-field font-heading text-[18px] font-bold",
                fields.rir === value ? "bg-ink text-canvas" : "bg-surface",
              )}
            >
              {value}
            </button>
          ))}
        </div>
      )}
      {error && (
        <p role="alert" className="text-note font-semibold text-danger">
          {error}
        </p>
      )}
      <button
        type="button"
        onClick={confirm}
        className="flex min-h-16 items-center justify-center gap-2 rounded-btn bg-primary text-[20px] font-bold text-on-primary active:bg-primary-deep"
      >
        <Icon name="check" size={28} />
        Готово
      </button>
      <div className="flex justify-between">
        {!showRir && <Minor onPress={() => setShowRir(true)}>Запас</Minor>}
        {isLoaded(item.mode) && !fields.unknown && (
          <Minor onPress={() => change({ unknown: true })}>Вага невідома</Minor>
        )}
        <Minor onPress={onSkip}>Пропустити</Minor>
      </div>
    </div>
  );
}

function Minor({ children, onPress }: { children: string; onPress: () => void }) {
  return (
    <button
      type="button"
      onClick={onPress}
      className="min-h-11 min-w-11 rounded-field px-2 text-note font-semibold text-muted active:opacity-60"
    >
      {children}
    </button>
  );
}

const sameSource = (typed: string, draft: string | null | undefined) =>
  parseDecimal(typed) === (draft ?? null);

function Stepper({
  name,
  value,
  unit,
  source,
  inputMode,
  onChange,
  onStep,
}: {
  name: string;
  value: string;
  unit: string;
  source?: string | null;
  inputMode: "decimal" | "numeric";
  onChange: (value: string) => void;
  onStep: (sign: 1 | -1) => void;
}) {
  return (
    <div className="flex items-stretch gap-2">
      <StepButton icon="minus" label={`${name}: менше`} onPress={() => onStep(-1)} />
      <label className="flex min-w-0 flex-1 flex-col items-center rounded-field bg-surface pt-2 pb-1.5">
        <span className="sr-only">{name}</span>
        <input
          value={value}
          inputMode={inputMode}
          enterKeyHint="done"
          autoComplete="off"
          placeholder="—"
          onChange={(e) => onChange(e.target.value)}
          onFocus={(e) => e.target.select()}
          onKeyDown={(e) => {
            if (e.key === "Enter") e.currentTarget.blur();
          }}
          className="w-full bg-transparent text-center font-heading text-load font-extrabold outline-none"
        />
        <span className="text-mini text-muted">
          {unit}
          {source && SOURCE[source] && unit.length < MAX_UNIT ? ` · ${SOURCE[source]}` : ""}
        </span>
      </label>
      <StepButton icon="plus" label={`${name}: більше`} onPress={() => onStep(1)} />
    </div>
  );
}

function StepButton({
  icon,
  label,
  onPress,
}: {
  icon: "plus" | "minus";
  label: string;
  onPress: () => void;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onPress}
      className="flex w-16 flex-none items-center justify-center rounded-field bg-surface active:opacity-60"
    >
      <Icon name={icon} size={26} />
    </button>
  );
}

