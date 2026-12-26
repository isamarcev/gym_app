"use client";

import { useState } from "react";
import { SubPage } from "@/components/chrome/Page";
import { ExerciseForm } from "@/components/exercise/ExerciseForm";
import { searchExercises } from "@/components/exercise/ExercisePicker";
import { Button, Field, FIELD, Notice, Segments, Toggle } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { Sheet } from "@/components/ui/Sheet";
import { editExercise } from "@/lib/diary";
import { EQUIPMENT_LABEL, GROUP_LABEL, isLoaded, kg, MODE_LABEL, parseDecimal } from "@/lib/format";
import type { Exercise } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useExercises } from "@/lib/useExercises";

type Filter = "all" | "own" | "archived";

export function ExercisesContainer() {
  const { load, list, put } = useExercises();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [editing, setEditing] = useState<Exercise | null>(null);
  const [creating, setCreating] = useState(false);
  const pool =
    filter === "archived"
      ? list.filter((e) => e.archived).map((e) => ({ ...e, archived: false }))
      : list.filter((e) => filter === "all" || e.isCustom);
  const found = searchExercises(pool, query);

  return (
    <SubPage title="Вправи" parent="/settings">
      <input
        type="search"
        aria-label="Пошук вправи"
        placeholder="Назва або синонім"
        className={FIELD}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <Segments
        label="Які показати"
        value={filter}
        onChange={setFilter}
        options={[
          { value: "all", label: "Усі" },
          { value: "own", label: "Свої" },
          { value: "archived", label: "Приховані" },
        ]}
      />
      <Button icon="plus" onPress={() => setCreating(true)}>
        Нова вправа
      </Button>
      <LoadState load={load}>
        {() =>
          found.length ? (
            <ul className="overflow-hidden rounded-card bg-card">
              {found.map((e) => (
                <li key={e.id} className="border-b border-line last:border-0">
                  <button
                    type="button"
                    onClick={() => setEditing(list.find((x) => x.id === e.id) ?? null)}
                    className="flex min-h-14 w-full flex-col justify-center px-4 py-2 text-left active:bg-surface"
                  >
                    <span className="text-copy font-semibold">{e.name}</span>
                    <span className="text-mini text-muted">
                      {GROUP_LABEL[e.muscleGroup]} · {EQUIPMENT_LABEL[e.equipmentKey]}
                      {isLoaded(e.mode) ? ` · крок ${kg(e.stepKg)} кг` : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-copy text-muted">Нічого не знайдено.</p>
          )
        }
      </LoadState>
      {creating && (
        <Sheet title="Нова вправа" onClose={() => setCreating(false)}>
          <ExerciseForm
            initialName={query}
            onCreated={(exercise) => {
              put(exercise);
              setCreating(false);
            }}
          />
        </Sheet>
      )}
      {editing && (
        <EditSheet
          exercise={editing}
          onClose={() => setEditing(null)}
          onSaved={(exercise) => {
            put(exercise);
            setEditing(null);
          }}
        />
      )}
    </SubPage>
  );
}

function EditSheet({
  exercise,
  onClose,
  onSaved,
}: {
  exercise: Exercise;
  onClose: () => void;
  onSaved: (exercise: Exercise) => void;
}) {
  const [name, setName] = useState(exercise.name);
  const [step, setStep] = useState(kg(exercise.stepKg));
  const [archived, setArchived] = useState(exercise.archived);
  const { busy, error, setError, run } = useAction();
  return (
    <Sheet
      title="Вправа"
      onClose={onClose}
      footer={
        <Button
          tone="primary"
          size="lg"
          disabled={busy}
          onPress={() => {
            const stepKg = parseDecimal(step);
            if (!stepKg || !Number(stepKg)) return setError("Крок ваги має бути більшим за нуль");
            void run(async () => onSaved(await editExercise(exercise.id, { name, stepKg, archived })));
          }}
        >
          Зберегти
        </Button>
      }
    >
      <Field label="Назва" hint="Минулі тренування збережуть стару назву">
        <input className={FIELD} value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      {isLoaded(exercise.mode) && (
        <Field label="Крок ваги, кг">
          <input className={FIELD} inputMode="decimal" value={step} onChange={(e) => setStep(e.target.value)} />
        </Field>
      )}
      <Toggle checked={archived} onChange={setArchived}>
        Не показувати в пошуку
      </Toggle>
      <p className="text-note text-muted">
        {MODE_LABEL[exercise.mode]}, {EQUIPMENT_LABEL[exercise.equipmentKey].toLocaleLowerCase("uk")}.
        Щоб змінити облік або обладнання, створіть нову вправу: їхні результати не можна порівнювати.
      </p>
      {error && <Notice tone="danger">{error}</Notice>}
    </Sheet>
  );
}
