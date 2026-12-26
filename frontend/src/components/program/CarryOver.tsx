"use client";

import { useState } from "react";
import { Button, Notice } from "@/components/ui/controls";
import { Sheet } from "@/components/ui/Sheet";
import { cn } from "@/lib/cn";
import { getProgram, publishRevision } from "@/lib/diary";
import { plannedText } from "@/lib/format";
import type { PlannedSet, Program, Session } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useLoad } from "@/lib/useLoad";

interface Change {
  key: string;
  exercise: string;
  before: PlannedSet;
  after: PlannedSet;
}

/** The new row keeps the range; only what was really done moves into it. */
function carried(row: PlannedSet, actual: { loadKg: string | null; reps: number | null; seconds: number | null }): PlannedSet {
  if (row.seconds !== null) return { ...row, seconds: actual.seconds ?? row.seconds };
  const reps = actual.reps;
  if (reps === null) return row;
  // why: a row without a range means "as many as feels right" and stays so.
  if (row.repsMin === null && row.repsMax === null && row.repsTarget === null)
    return { ...row, loadKg: actual.loadKg ?? row.loadKg };
  const fixed = row.repsMin === row.repsMax;
  return {
    ...row,
    loadKg: actual.loadKg ?? row.loadKg,
    repsMin: fixed ? reps : Math.min(row.repsMin ?? reps, reps),
    repsMax: fixed ? reps : Math.max(row.repsMax ?? reps, reps),
    repsTarget: fixed ? reps : row.repsTarget,
  };
}

function findChanges(session: Session, program: Program): Change[] {
  const current = new Map(
    program.days.flatMap((d) => d.items.flatMap((i) => i.sets.map((s) => [s.key, s] as const))),
  );
  return session.items.flatMap((item) =>
    item.sets.flatMap((row) => {
      const before = row.planned && current.get(row.planned.key);
      if (!before || !row.actual || row.kind === "warmup") return [];
      const after = carried(before, row.actual);
      return JSON.stringify(after) === JSON.stringify(before)
        ? []
        : [{ key: before.key, exercise: item.name, before, after }];
    }),
  );
}

/** Pick which results become the next plan; nothing is raised by itself. */
export function CarryOver({ session, onClose }: { session: Session; onClose: () => void }) {
  const load = useLoad(session.programId!, () => getProgram(session.programId!));
  const [picked, setPicked] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  const program = load.data;
  const changes = program ? findChanges(session, program) : [];

  const apply = () =>
    void run(async () => {
      if (!program) return;
      const chosen = new Map(changes.filter((c) => picked.includes(c.key)).map((c) => [c.key, c.after]));
      const { name, goal, startsOn, endsOn, roundsTarget, weeklyTarget } = program;
      await publishRevision(program.id, {
        name,
        goal,
        startsOn,
        endsOn,
        roundsTarget,
        weeklyTarget,
        baseRevision: program.revisionNo,
        days: program.days.map(({ key, name: dayName, note, items }) => ({
          key,
          name: dayName,
          note,
          items: items.map((item) => ({
            ...item,
            sets: item.sets.map((row) => chosen.get(row.key) ?? row),
          })),
        })),
      });
      setSaved(true);
    });

  return (
    <Sheet
      title="Перенести в план"
      onClose={onClose}
      footer={
        saved ? (
          <Button size="lg" onPress={onClose}>
            Закрити
          </Button>
        ) : (
          <Button tone="primary" size="lg" disabled={busy || !picked.length} onPress={apply}>
            {picked.length ? `Змінити рядків: ${picked.length}` : "Оберіть зміни"}
          </Button>
        )
      }
    >
      {error && <Notice tone="danger">{error}</Notice>}
      {load.error && <Notice tone="danger">{load.error}</Notice>}
      {saved ? (
        <p className="text-copy">Нову версію плану збережено. Це тренування лишилося зі своїм планом.</p>
      ) : !program ? (
        !load.error && <p className="text-copy text-muted">Порівнюю з планом…</p>
      ) : changes.length ? (
        <>
          <p className="text-copy text-muted">
            Позначте, що має стати планом наступного разу. Інше не зміниться.
          </p>
          <Button onPress={() => setPicked(picked.length === changes.length ? [] : changes.map((c) => c.key))}>
            {picked.length === changes.length ? "Зняти всі" : "Позначити всі"}
          </Button>
          <ul className="overflow-hidden rounded-card bg-card">
            {changes.map((c) => {
              const on = picked.includes(c.key);
              return (
                <li key={c.key} className="border-b border-line last:border-0">
                  <button
                    type="button"
                    role="checkbox"
                    aria-checked={on}
                    onClick={() =>
                      setPicked(on ? picked.filter((k) => k !== c.key) : [...picked, c.key])
                    }
                    className="flex min-h-14 w-full items-center gap-3 px-4 py-2 text-left"
                  >
                    <span
                      className={cn(
                        "flex h-6 w-6 flex-none items-center justify-center rounded-md border-2 text-note font-bold",
                        on ? "border-done bg-done text-canvas" : "border-muted",
                      )}
                    >
                      {on && "✓"}
                    </span>
                    <span className="flex-1 text-copy">{c.exercise}</span>
                    <span className="font-heading text-[18px] font-bold">
                      {plannedText(c.before)} → {plannedText(c.after)}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </>
      ) : (
        <p className="text-copy text-muted">Усе виконано точно за планом, переносити нічого.</p>
      )}
    </Sheet>
  );
}
