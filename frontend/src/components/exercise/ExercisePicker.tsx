"use client";

import { useMemo, useState } from "react";
import { ExerciseForm } from "@/components/exercise/ExerciseForm";
import { Button, FIELD, Segments } from "@/components/ui/controls";
import { Sheet } from "@/components/ui/Sheet";
import { EQUIPMENT_LABEL, GROUP_LABEL } from "@/lib/format";
import type { Exercise } from "@/lib/types";

const ALL = "all";

/** Search over names and synonyms; every typed word has to be present. */
export function searchExercises(exercises: Exercise[], query: string, group = ALL): Exercise[] {
  const lower = (text: string) => text.toLocaleLowerCase("uk");
  const wanted = lower(query).trim();
  const words = wanted.split(/\s+/).filter(Boolean);
  const found = exercises.filter((e) => {
    if (e.archived || (group !== ALL && e.muscleGroup !== group)) return false;
    const text = lower([e.name, ...e.aliases].join(" "));
    return words.every((w) => text.includes(w));
  });
  if (!wanted) return found;
  // "планка" must offer the plank before the side plank.
  const rank = (e: Exercise) => {
    const names = [e.name, ...e.aliases].map(lower);
    if (names.includes(wanted)) return 0;
    return names.some((n) => n.startsWith(wanted)) ? 1 : 2;
  };
  return found.sort((a, b) => rank(a) - rank(b));
}

export function ExercisePicker({
  title,
  exercises,
  suggested = [],
  exclude,
  onPick,
  onCreated,
  onClose,
}: {
  title: string;
  exercises: Exercise[];
  /** Ids shown first: the planned alternatives. */
  suggested?: string[];
  exclude?: string;
  onPick: (exercise: Exercise) => void;
  onCreated: (exercise: Exercise) => void;
  onClose: () => void;
}) {
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState(ALL);
  const [creating, setCreating] = useState(false);
  const found = useMemo(
    () => searchExercises(exercises, query, group).filter((e) => e.id !== exclude),
    [exercises, query, group, exclude],
  );
  const first = exercises.filter((e) => suggested.includes(e.id) && e.id !== exclude);

  if (creating) {
    return (
      <Sheet title="Нова вправа" onClose={() => setCreating(false)}>
        <ExerciseForm
          initialName={query}
          onCreated={(exercise) => {
            onCreated(exercise);
            onPick(exercise);
          }}
        />
      </Sheet>
    );
  }

  return (
    <Sheet
      title={title}
      onClose={onClose}
      footer={
        <Button icon="plus" onPress={() => setCreating(true)}>
          Створити свою
        </Button>
      }
    >
      <div className="sticky top-0 z-10 flex flex-col gap-2 bg-canvas pb-1">
        <input
          type="search"
          className={FIELD}
          placeholder="Назва або синонім"
          aria-label="Пошук вправи"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <Segments
          label="Група м’язів"
          value={group}
          onChange={setGroup}
          options={[
            { value: ALL, label: "Усі" },
            ...Object.entries(GROUP_LABEL).map(([value, label]) => ({ value, label })),
          ]}
        />
      </div>
      {first.length > 0 && !query && (
        <List heading="Заміни з плану" items={first} onPick={onPick} />
      )}
      {found.length > 0 ? (
        <List items={found} onPick={onPick} />
      ) : (
        <p className="py-4 text-copy text-muted">Нічого не знайдено. Створіть свою вправу.</p>
      )}
    </Sheet>
  );
}

function List({
  heading,
  items,
  onPick,
}: {
  heading?: string;
  items: Exercise[];
  onPick: (exercise: Exercise) => void;
}) {
  return (
    <div>
      {heading && <h3 className="pb-1 text-note font-semibold text-muted">{heading}</h3>}
      <ul className="overflow-hidden rounded-card bg-card">
        {items.map((e) => (
          <li key={e.id} className="border-b border-line last:border-0">
            <button
              type="button"
              onClick={() => onPick(e)}
              className="flex min-h-14 w-full flex-col justify-center px-4 py-2 text-left active:bg-surface"
            >
              <span className="text-copy font-semibold">{e.name}</span>
              <span className="text-mini text-muted">
                {GROUP_LABEL[e.muscleGroup]} · {EQUIPMENT_LABEL[e.equipmentKey]}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
