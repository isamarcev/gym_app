"use client";

import Link from "next/link";
import { useState } from "react";
import { Button, Card, StateBlock } from "@/components/ui/controls";
import { cn } from "@/lib/cn";
import type { ProgramAction } from "@/lib/diary";
import { exercisesCount, localDate, longDate, minutes, setsCount } from "@/lib/format";
import type { DaySlot, Today } from "@/lib/types";

const DAY_STATUS: Record<DaySlot["status"], string> = {
  pending: "Відкрито",
  done: "Виконано",
  skipped: "Пропущено",
};

export function TodayScreen({
  today,
  busy,
  onStart,
  onContinue,
  onAction,
  onCreateProgram,
}: {
  today: Today;
  busy: boolean;
  onStart: (body: { slotId?: string; programId?: string; dayKey?: string }) => void;
  onContinue: (id: string) => void;
  onAction: (action: ProgramAction, slotId?: string) => void;
  onCreateProgram: () => void;
}) {
  const { activeSession: active, nextSlot: next, program } = today;
  return (
    <>
      <p className="-mt-2 text-copy text-muted">{longDate(today.date)}</p>
      {active ? (
        <Card className="flex flex-col gap-3">
          <div>
            <p className="text-note text-muted">Тренування триває</p>
            <h2 className="font-heading text-[36px] leading-tight font-extrabold">{active.name}</h2>
            <p className="text-copy text-muted">
              Виконано {setsCount(active.summary.workSets)}, почато о{" "}
              {new Date(active.startedAt).toLocaleTimeString("uk", {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </p>
          </div>
          <Button tone="primary" size="lg" onPress={() => onContinue(active.id)}>
            Продовжити
          </Button>
        </Card>
      ) : next ? (
        <NextDay slot={next} busy={busy} onStart={() => onStart({ slotId: next.id })} />
      ) : today.roundComplete && program ? (
        <RoundComplete today={today} busy={busy} onAction={onAction} />
      ) : (
        <StateBlock
          title="Ще немає активної програми"
          text="Складіть програму з днів і вправ або почніть вільне тренування без плану."
          action={{ label: "Скласти програму", onPress: onCreateProgram }}
        />
      )}

      <Week week={today.weeklySummary} />

      {program && !active && (
        <Days today={today} busy={busy} onStart={onStart} onAction={onAction} />
      )}
      {!active && (
        <Button size="lg" disabled={busy} onPress={() => onStart({})}>
          Вільне тренування
        </Button>
      )}
    </>
  );
}

function NextDay({
  slot,
  busy,
  onStart,
}: {
  slot: DaySlot;
  busy: boolean;
  onStart: () => void;
}) {
  return (
    <Card className="flex flex-col gap-3">
      <div>
        <p className="text-note text-muted">Наступний день</p>
        <h2 className="font-heading text-[44px] leading-none font-extrabold">{slot.dayName}</h2>
        <p className="pt-2 text-copy text-muted">
          {exercisesCount(slot.exerciseCount)} · {setsCount(slot.setCount)} · близько{" "}
          {minutes(slot.estimatedSeconds)}
        </p>
        {slot.note && <p className="pt-1 text-copy">{slot.note}</p>}
      </div>
      <Button tone="primary" size="lg" disabled={busy} onPress={onStart}>
        Почати тренування
      </Button>
    </Card>
  );
}

function RoundComplete({
  today,
  busy,
  onAction,
}: {
  today: Today;
  busy: boolean;
  onAction: (action: ProgramAction) => void;
}) {
  const program = today.program!;
  const done = today.availableDays.filter((d) => d.status === "done").length;
  const last = program.roundsTarget !== null && program.currentRound >= program.roundsTarget;
  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h2 className="font-heading text-[30px] leading-tight font-extrabold">
          Коло {program.currentRound} закрито
        </h2>
        <p className="text-copy text-muted">
          Виконано {done} з {today.availableDays.length} днів.
          {last ? " Це було останнє заплановане коло." : ""}
        </p>
      </div>
      <Button tone="primary" size="lg" disabled={busy} onPress={() => onAction("next_round")}>
        Ще коло
      </Button>
      <Link
        href={`/programs/${program.id}`}
        className="flex min-h-11 items-center justify-center rounded-btn bg-surface px-4 font-semibold"
      >
        Змінити наступне коло
      </Link>
      <Button tone="danger" disabled={busy} onPress={() => onAction("archive")}>
        Завершити програму
      </Button>
    </Card>
  );
}

function Week({ week }: { week: Today["weeklySummary"] }) {
  const slots = Math.max(week.target ?? 0, week.sessions, 1);
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-baseline justify-between">
        <h2 className="text-copy font-bold">Цей тиждень</h2>
        <p className="font-heading text-title font-bold">
          {week.target ? `${week.sessions} з ${week.target}` : week.sessions}
        </p>
      </div>
      <div aria-hidden className="flex gap-1">
        {Array.from({ length: slots }, (_, i) => (
          <span
            key={i}
            className={cn("h-3 flex-1 rounded-full", i < week.sessions ? "bg-done" : "bg-surface")}
          />
        ))}
      </div>
      <p className="text-note text-muted">
        Від {localDate(week.start).toLocaleDateString("uk", { day: "numeric", month: "long" })}:{" "}
        {week.workSets} робочих, кардіо {week.cardioSeconds ? minutes(week.cardioSeconds) : "0 хв"}
      </p>
    </Card>
  );
}

function Days({
  today,
  busy,
  onStart,
  onAction,
}: {
  today: Today;
  busy: boolean;
  onStart: (body: { slotId?: string; programId?: string; dayKey?: string }) => void;
  onAction: (action: ProgramAction, slotId?: string) => void;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const program = today.program!;
  return (
    <section>
      <h2 className="pb-2 text-copy font-bold">
        {program.name}, коло {program.currentRound}
        {program.roundsTarget ? ` з ${program.roundsTarget}` : ""}
      </h2>
      <ul className="overflow-hidden rounded-card bg-card">
        {today.availableDays.map((day) => (
          <li key={day.id} className="border-b border-line last:border-0">
            <button
              type="button"
              aria-expanded={open === day.id}
              onClick={() => setOpen(open === day.id ? null : day.id)}
              className="flex min-h-14 w-full items-center justify-between gap-3 px-4 text-left"
            >
              <span className="text-copy font-semibold">{day.dayName}</span>
              <span
                className={cn("text-note", day.status === "done" ? "text-done" : "text-muted")}
              >
                {DAY_STATUS[day.status]}
              </span>
            </button>
            {open === day.id && (
              <div className="flex flex-wrap gap-2 px-4 pb-3">
                {day.status === "pending" ? (
                  <>
                    <Button disabled={busy} onPress={() => onStart({ slotId: day.id })}>
                      Почати цей день
                    </Button>
                    <Button disabled={busy} onPress={() => onAction("skip_slot", day.id)}>
                      Пропустити
                    </Button>
                  </>
                ) : (
                  <Button
                    disabled={busy}
                    onPress={() => onStart({ programId: program.id, dayKey: day.dayKey })}
                  >
                    Повторити додатково
                  </Button>
                )}
                {day.status === "skipped" && (
                  <Button disabled={busy} onPress={() => onAction("undo_skip", day.id)}>
                    Повернути день
                  </Button>
                )}
                {day.sessionId && (
                  <Link
                    href={`/history/${day.sessionId}`}
                    className="flex min-h-11 items-center rounded-btn bg-surface px-4 font-semibold"
                  >
                    Підсумок
                  </Link>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
