"use client";

import { useState } from "react";
import { Button, Field, FIELD, IconButton, Notice } from "@/components/ui/controls";
import { cn } from "@/lib/cn";
import { isLoaded, isTimed, LOAD_UNIT, MODE_LABEL } from "@/lib/format";
import { copySet, newSet, parseQuick, type ItemDraft, type SetDraft } from "@/lib/programDraft";
import type { Exercise } from "@/lib/types";

const CELL =
  "min-h-11 w-full min-w-0 rounded-field border border-line bg-canvas px-1 text-center font-heading text-[18px] font-bold";

function summary(item: ItemDraft, exercise: Exercise): string {
  const work = item.sets.filter((s) => s.kind !== "warmup");
  const texts = work.map((s) => (s.load ? `${s.load}×${s.amount}` : s.amount || "?"));
  const unit = exercise.mode === "cardio" ? " хв" : exercise.mode === "timed" ? " с" : "";
  const body =
    texts.length && texts.every((t) => t === texts[0])
      ? `${texts.length} × (${texts[0]}${unit})`
      : texts.map((t) => t + unit).join(" · ");
  return [body, item.rest && `відпочинок ${item.rest} с`].filter(Boolean).join(" · ");
}

export function ItemEditor({
  item,
  exercise,
  exercises,
  open,
  first,
  last,
  dragging,
  handle,
  onToggle,
  onChange,
  onMove,
  onRemove,
  onPickAlternative,
}: {
  item: ItemDraft;
  exercise: Exercise;
  exercises: Map<string, Exercise>;
  open: boolean;
  first: boolean;
  last: boolean;
  dragging: boolean;
  handle: React.HTMLAttributes<HTMLElement>;
  onToggle: () => void;
  onChange: (item: ItemDraft) => void;
  onMove: (shift: 1 | -1) => void;
  onRemove: () => void;
  onPickAlternative: () => void;
}) {
  return (
    <section
      aria-label={exercise.name}
      className={cn("rounded-card bg-card", dragging && "opacity-60 ring-2 ring-primary")}
    >
      <div className="flex items-center pr-1">
        <span
          {...handle}
          aria-hidden
          className="flex h-14 w-10 flex-none cursor-grab items-center justify-center text-muted"
        >
          ⠿
        </span>
        <button
          type="button"
          aria-expanded={open}
          onClick={onToggle}
          className="min-h-14 min-w-0 flex-1 py-2 text-left"
        >
          <span className="block text-copy leading-tight font-bold">{exercise.name}</span>
          <span className="block text-note text-muted">{summary(item, exercise)}</span>
        </button>
        <IconButton icon="up" label={`${exercise.name}: вище`} disabled={first} onPress={() => onMove(-1)} />
        <IconButton icon="down" label={`${exercise.name}: нижче`} disabled={last} onPress={() => onMove(1)} />
      </div>
      {open && (
        <div className="flex flex-col gap-3 px-3 pb-3">
          <p className="text-note text-muted">{MODE_LABEL[exercise.mode]}</p>
          <QuickEntry item={item} exercise={exercise} onChange={onChange} />
          <Rows item={item} exercise={exercise} onChange={onChange} />
          <div className="grid grid-cols-2 gap-3">
            <Field label="Відпочинок, с">
              <input
                className={FIELD}
                inputMode="numeric"
                value={item.rest}
                onChange={(e) => onChange({ ...item, rest: e.target.value })}
              />
            </Field>
            <Field label="Плановий час, хв">
              <input
                className={FIELD}
                inputMode="decimal"
                value={item.plannedMinutes}
                onChange={(e) => onChange({ ...item, plannedMinutes: e.target.value })}
              />
            </Field>
          </div>
          <Field label="Нотатка">
            <input
              className={FIELD}
              value={item.note}
              onChange={(e) => onChange({ ...item, note: e.target.value })}
            />
          </Field>
          <div>
            <p className="pb-1 text-mini font-medium text-muted">Чим можна замінити</p>
            <div className="flex flex-wrap gap-2">
              {item.alternatives.map((id) => (
                <button
                  key={id}
                  type="button"
                  aria-label={`Прибрати заміну ${exercises.get(id)?.name ?? ""}`}
                  onClick={() =>
                    onChange({ ...item, alternatives: item.alternatives.filter((a) => a !== id) })
                  }
                  className="min-h-11 rounded-field bg-surface px-3 text-note font-semibold"
                >
                  {exercises.get(id)?.name ?? "Вправа"} ✕
                </button>
              ))}
              <Button icon="plus" onPress={onPickAlternative}>
                Заміна
              </Button>
            </div>
          </div>
          <Button tone="danger" icon="trash" onPress={onRemove}>
            Прибрати вправу
          </Button>
        </div>
      )}
    </section>
  );
}

/** "3 × 8–12" makes three independent rows; weight and target fill them all. */
function QuickEntry({
  item,
  exercise,
  onChange,
}: {
  item: ItemDraft;
  exercise: Exercise;
  onChange: (item: ItemDraft) => void;
}) {
  const [text, setText] = useState("");
  const [load, setLoad] = useState("");
  const [target, setTarget] = useState("");
  const [error, setError] = useState<string | null>(null);
  const loaded = isLoaded(exercise.mode);
  const timed = isTimed(exercise.mode);

  function apply() {
    const quick = text.trim() ? parseQuick(text) : null;
    if (text.trim() && !quick) return setError("Напишіть, наприклад, 3 × 8–12");
    setError(null);
    const warmup = item.sets.filter((s) => s.kind === "warmup");
    const work = item.sets.filter((s) => s.kind !== "warmup");
    const template = work[work.length - 1] ?? newSet(exercise, "8–12");
    // Existing rows keep their keys, so history still matches row to row.
    const rows = quick
      ? Array.from({ length: quick.count }, (_, i) => ({
          ...(work[i] ?? copySet(template)),
          amount: quick.amount,
          target: "",
        }))
      : work;
    onChange({
      ...item,
      sets: [
        ...warmup,
        ...rows.map((row) => ({
          ...row,
          load: load.trim() || row.load,
          target: target.trim() || row.target,
        })),
      ],
    });
    setText("");
    setLoad("");
    setTarget("");
  }

  return (
    <form
      className="flex flex-col gap-2 rounded-field bg-surface p-2.5"
      onSubmit={(event) => {
        event.preventDefault();
        apply();
      }}
    >
      <p className="text-mini font-medium text-muted">Заповнити всі робочі підходи одразу</p>
      <div className={cn("grid items-end gap-2", loaded ? "grid-cols-[1.3fr_1fr_1fr]" : timed ? "grid-cols-1" : "grid-cols-2")}>
        <Field label={timed ? (exercise.mode === "cardio" ? "Підходи × хв" : "Підходи × с") : "Схема"}>
          <input
            className={FIELD}
            placeholder={timed ? "2 × 60" : "3 × 8–12"}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        </Field>
        {loaded && (
          <Field label="Вага, кг">
            <input
              className={FIELD}
              inputMode="decimal"
              value={load}
              onChange={(e) => setLoad(e.target.value)}
            />
          </Field>
        )}
        {!timed && (
          <Field label="Ціль, повт.">
            <input
              className={FIELD}
              inputMode="numeric"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </Field>
        )}
      </div>
      {error && <Notice tone="danger">{error}</Notice>}
      <Button type="submit" tone="ghost" disabled={!text.trim() && !load.trim() && !target.trim()}>
        Застосувати
      </Button>
    </form>
  );
}

function Rows({
  item,
  exercise,
  onChange,
}: {
  item: ItemDraft;
  exercise: Exercise;
  onChange: (item: ItemDraft) => void;
}) {
  const [details, setDetails] = useState(() =>
    item.sets.some((s) => s.target || s.rest || s.rir),
  );
  const loaded = isLoaded(exercise.mode);
  const timed = isTimed(exercise.mode);
  const cardio = exercise.mode === "cardio";
  const patch = (key: string, change: Partial<SetDraft>) =>
    onChange({ ...item, sets: item.sets.map((s) => (s.key === key ? { ...s, ...change } : s)) });
  const columns = loaded ? "grid-cols-[44px_1fr_1fr_44px]" : "grid-cols-[44px_1fr_44px]";
  let number = 0;

  return (
    <div className="flex flex-col gap-1.5">
      <div className={cn("grid items-end gap-1.5 text-center text-mini text-muted", columns)}>
        <span>№</span>
        {loaded && <span>{LOAD_UNIT[exercise.mode]}</span>}
        <span>{cardio ? "хв" : timed ? "с" : "повт."}</span>
        <span />
      </div>
      {item.sets.map((row, index) => {
        const label = row.kind === "warmup" ? "Р" : String(++number);
        const name = row.kind === "warmup" ? "розминка" : `підхід ${label}`;
        return (
          <div key={row.key} className="flex flex-col gap-1.5">
            <div className={cn("grid items-center gap-1.5", columns)}>
              <button
                type="button"
                disabled={cardio}
                aria-label={`${name}: змінити тип`}
                title="Розминка або робочий"
                onClick={() =>
                  patch(row.key, { kind: row.kind === "warmup" ? "work" : "warmup" })
                }
                className={cn(
                  "min-h-11 rounded-field font-heading text-[18px] font-bold",
                  row.kind === "warmup" ? "bg-primary text-on-primary" : "bg-surface",
                )}
              >
                {label}
              </button>
              {loaded && (
                <input
                  className={CELL}
                  inputMode="decimal"
                  placeholder="—"
                  aria-label={`${name}, вага`}
                  value={row.load}
                  onChange={(e) => patch(row.key, { load: e.target.value })}
                />
              )}
              <input
                className={CELL}
                inputMode={timed ? "decimal" : "text"}
                placeholder={timed ? "60" : "—"}
                aria-label={`${name}, ${timed ? "час" : "повтори"}`}
                value={row.amount}
                onChange={(e) => patch(row.key, { amount: e.target.value })}
              />
              <IconButton
                icon="close"
                label={`Прибрати ${name}`}
                disabled={item.sets.length === 1}
                onPress={() =>
                  onChange({ ...item, sets: item.sets.filter((s) => s.key !== row.key) })
                }
              />
            </div>
            {details && (
              <div className="mb-1 ml-[50px] grid grid-cols-3 gap-1.5">
                {!timed && (
                  <Small label="ціль" name={name} value={row.target} onChange={(target) => patch(row.key, { target })} />
                )}
                <Small label="відпочинок, с" name={name} value={row.rest} onChange={(rest) => patch(row.key, { rest })} />
                {!timed && (
                  <Small label="у запасі" name={name} value={row.rir} onChange={(rir) => patch(row.key, { rir })} />
                )}
              </div>
            )}
            {index === item.sets.length - 1 && (
              <div className="flex flex-wrap gap-2 pt-1">
                <Button
                  icon="plus"
                  onPress={() => onChange({ ...item, sets: [...item.sets, copySet(row)] })}
                >
                  Підхід
                </Button>
                {!cardio && (
                  <Button
                    onPress={() =>
                      onChange({
                        ...item,
                        sets: [
                          { ...copySet(item.sets[0]), kind: "warmup", target: "", rir: "" },
                          ...item.sets,
                        ],
                      })
                    }
                  >
                    + Розминка
                  </Button>
                )}
                <Button tone="ghost" onPress={() => setDetails(!details)}>
                  {details ? "Сховати деталі" : "Деталі рядків"}
                </Button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

function Small({
  label,
  name,
  value,
  onChange,
}: {
  label: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex flex-col">
      <span className="text-[12px] text-muted">{label}</span>
      <input
        className={CELL}
        inputMode="numeric"
        aria-label={`${name}, ${label}`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}
