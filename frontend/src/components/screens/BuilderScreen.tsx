"use client";

import { useState } from "react";
import { ExercisePicker } from "@/components/exercise/ExercisePicker";
import { ItemEditor } from "@/components/program/ItemEditor";
import { Button, Card, Field, FIELD, IconButton } from "@/components/ui/controls";
import { moved, useDragOrder } from "@/components/ui/useDragOrder";
import { cn } from "@/lib/cn";
import {
  copyDay,
  emptyDay,
  newItem,
  type DayDraft,
  type ItemDraft,
  type ProgramDraft,
} from "@/lib/programDraft";
import type { Exercise } from "@/lib/types";

const LETTERS = "ABCDEFGHIJKLMN";

export function BuilderScreen({
  draft,
  exercises,
  byId,
  focus,
  onChange,
  onExerciseCreated,
}: {
  draft: ProgramDraft;
  exercises: Exercise[];
  byId: Map<string, Exercise>;
  /** Day and card with the first wrong field. */
  focus: { dayKey?: string; itemKey?: string } | null;
  onChange: (draft: ProgramDraft) => void;
  onExerciseCreated: (exercise: Exercise) => void;
}) {
  const [chosenDay, setDayKey] = useState(draft.days[0]?.key);
  const [chosenItem, setOpenItem] = useState<string | null>(null);
  const [seenFocus, setSeenFocus] = useState(focus);
  const [picker, setPicker] = useState<{ alternativeFor?: string } | null>(null);
  if (focus !== seenFocus) {
    setSeenFocus(focus);
    if (focus?.dayKey) setDayKey(focus.dayKey);
    if (focus?.itemKey) setOpenItem(focus.itemKey);
  }
  const day = draft.days.find((d) => d.key === chosenDay) ?? draft.days[0];
  const dayIndex = draft.days.indexOf(day);

  const setDays = (days: DayDraft[]) => onChange({ ...draft, days });
  const setDay = (next: DayDraft) => setDays(draft.days.map((d) => (d.key === next.key ? next : d)));
  const setItem = (next: ItemDraft) =>
    setDay({ ...day, items: day.items.map((i) => (i.key === next.key ? next : i)) });
  const drag = useDragOrder((from, to) => setDay({ ...day, items: moved(day.items, from, to) }));

  return (
    <>
      <ProgramFields draft={draft} onChange={onChange} />

      <div role="group" aria-label="Дні програми" className="nosb flex gap-1.5 overflow-x-auto pt-1">
        {draft.days.map((d) => (
          <button
            key={d.key}
            type="button"
            aria-pressed={d.key === day.key}
            onClick={() => setDayKey(d.key)}
            className={cn(
              "min-h-12 min-w-14 flex-none rounded-field px-4 font-heading text-[20px] font-bold",
              d.key === day.key ? "bg-ink text-canvas" : "bg-card",
            )}
          >
            {d.name || "?"}
          </button>
        ))}
        <button
          type="button"
          onClick={() => {
            const used = new Set(draft.days.map((d) => d.name));
            const letter = [...LETTERS].find((l) => !used.has(l)) ?? "День";
            const next = emptyDay(letter);
            setDays([...draft.days, next]);
            setDayKey(next.key);
          }}
          className="min-h-12 flex-none rounded-field border border-dashed border-muted px-4 font-semibold"
        >
          + День
        </button>
      </div>

      <Card className="flex flex-col gap-3">
        <div className="grid grid-cols-[1fr_auto] items-end gap-2">
          <Field label="Назва дня">
            <input
              className={FIELD}
              value={day.name}
              onChange={(e) => setDay({ ...day, name: e.target.value })}
            />
          </Field>
          <div className="flex">
            <IconButton
              icon="back"
              label="День раніше"
              disabled={dayIndex === 0}
              onPress={() => setDays(moved(draft.days, dayIndex, dayIndex - 1))}
            />
            <IconButton
              icon="next"
              label="День пізніше"
              disabled={dayIndex === draft.days.length - 1}
              onPress={() => setDays(moved(draft.days, dayIndex, dayIndex + 1))}
            />
            <IconButton
              icon="copy"
              label="Копіювати день"
              onPress={() => {
                const next = copyDay(day);
                setDays([
                  ...draft.days.slice(0, dayIndex + 1),
                  next,
                  ...draft.days.slice(dayIndex + 1),
                ]);
                setDayKey(next.key);
              }}
            />
            <IconButton
              icon="trash"
              label="Видалити день"
              disabled={draft.days.length === 1}
              onPress={() => {
                const rest = draft.days.filter((d) => d.key !== day.key);
                setDays(rest);
                setDayKey(rest[Math.max(0, dayIndex - 1)].key);
              }}
            />
          </div>
        </div>
        <Field label="Нотатка до дня">
          <input
            className={FIELD}
            value={day.note}
            onChange={(e) => setDay({ ...day, note: e.target.value })}
          />
        </Field>
      </Card>

      {day.items.map((item, index) => {
        const exercise = byId.get(item.variantId);
        if (!exercise) return null;
        return (
          <div key={item.key} ref={drag.rowRef(index)}>
            <ItemEditor
              item={item}
              exercise={exercise}
              exercises={byId}
              open={chosenItem === item.key}
              first={index === 0}
              last={index === day.items.length - 1}
              dragging={drag.dragging === index}
              handle={drag.handle(index)}
              onToggle={() => setOpenItem(chosenItem === item.key ? null : item.key)}
              onChange={setItem}
              onMove={(shift) => setDay({ ...day, items: moved(day.items, index, index + shift) })}
              onRemove={() =>
                setDay({ ...day, items: day.items.filter((i) => i.key !== item.key) })
              }
              onPickAlternative={() => setPicker({ alternativeFor: item.key })}
            />
          </div>
        );
      })}
      <Button size="lg" icon="plus" onPress={() => setPicker({})}>
        Додати вправу
      </Button>

      {picker && (
        <ExercisePicker
          title={picker.alternativeFor ? "Можлива заміна" : `Вправа для дня «${day.name}»`}
          exercises={exercises}
          exclude={day.items.find((i) => i.key === picker.alternativeFor)?.variantId}
          onCreated={onExerciseCreated}
          onClose={() => setPicker(null)}
          onPick={(exercise) => {
            const target = day.items.find((i) => i.key === picker.alternativeFor);
            if (target) {
              setItem({
                ...target,
                alternatives: [...new Set([...target.alternatives, exercise.id])],
              });
            } else {
              const item = newItem(exercise);
              setDay({ ...day, items: [...day.items, item] });
              setOpenItem(item.key);
            }
            setPicker(null);
          }}
        />
      )}
    </>
  );
}

function ProgramFields({
  draft,
  onChange,
}: {
  draft: ProgramDraft;
  onChange: (draft: ProgramDraft) => void;
}) {
  const [open, setOpen] = useState(Boolean(draft.goal || draft.startsOn || draft.rounds));
  const set = (patch: Partial<ProgramDraft>) => onChange({ ...draft, ...patch });
  return (
    <Card className="flex flex-col gap-3">
      <div className="grid grid-cols-[1fr_96px] gap-3">
        <Field label="Назва програми">
          <input
            className={FIELD}
            placeholder="Full Body"
            value={draft.name}
            onChange={(e) => set({ name: e.target.value })}
          />
        </Field>
        <Field label="На тиждень">
          <input
            className={FIELD}
            inputMode="numeric"
            value={draft.weekly}
            onChange={(e) => set({ weekly: e.target.value })}
          />
        </Field>
      </div>
      {open ? (
        <>
          <Field label="Мета">
            <input className={FIELD} value={draft.goal} onChange={(e) => set({ goal: e.target.value })} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Початок">
              <input
                type="date"
                className={FIELD}
                value={draft.startsOn}
                onChange={(e) => set({ startsOn: e.target.value })}
              />
            </Field>
            <Field label="Кінець">
              <input
                type="date"
                className={FIELD}
                value={draft.endsOn}
                onChange={(e) => set({ endsOn: e.target.value })}
              />
            </Field>
          </div>
          <Field label="Скільки кіл" hint="Коло — усі дні програми по черзі">
            <input
              className={FIELD}
              inputMode="numeric"
              value={draft.rounds}
              onChange={(e) => set({ rounds: e.target.value })}
            />
          </Field>
        </>
      ) : (
        <Button tone="ghost" onPress={() => setOpen(true)}>
          Мета, дати, кількість кіл
        </Button>
      )}
    </Card>
  );
}
