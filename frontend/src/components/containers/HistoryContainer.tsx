"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { TabPage } from "@/components/chrome/Page";
import { MonthCalendar } from "@/components/progress/MonthCalendar";
import { Button, FIELD, Notice, StateBlock } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { listPrograms, listSessions } from "@/lib/diary";
import { isoDate, longDate, minutes, setsCount } from "@/lib/format";
import type { SessionHeader } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useExercises } from "@/lib/useExercises";
import { useLoad } from "@/lib/useLoad";

export function HistoryContainer() {
  const [month, setMonth] = useState(() => new Date(new Date().getFullYear(), new Date().getMonth(), 1));
  const [day, setDay] = useState<string | null>(null);
  const [variantId, setVariant] = useState("");
  const [programId, setProgram] = useState("");
  const [more, setMore] = useState<SessionHeader[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const exercises = useExercises();
  const programs = useLoad("programs", listPrograms);
  const { busy, error, run } = useAction();

  const filter = { variantId, programId };
  const key = JSON.stringify(filter);
  const list = useLoad(key, () => listSessions(filter));
  const inMonth = useLoad(`${key}${isoDate(month)}`, () =>
    listSessions({
      ...filter,
      from: isoDate(month),
      to: isoDate(new Date(month.getFullYear(), month.getMonth() + 1, 0)),
      limit: 100,
    }),
  );
  const first = list.data;
  useEffect(() => {
    setMore([]);
    setCursor(first?.nextCursor ?? null);
  }, [first]);

  return (
    <TabPage title="Історія">
      <div className="grid grid-cols-2 gap-2">
        <select
          aria-label="Вправа"
          className={FIELD}
          value={variantId}
          onChange={(e) => setVariant(e.target.value)}
        >
          <option value="">Усі вправи</option>
          {exercises.list.map((e) => (
            <option key={e.id} value={e.id}>
              {e.name}
            </option>
          ))}
        </select>
        <select
          aria-label="Програма"
          className={FIELD}
          value={programId}
          onChange={(e) => setProgram(e.target.value)}
        >
          <option value="">Усі програми</option>
          {(programs.data ?? []).map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>
      <MonthCalendar
        month={month}
        marked={new Set((inMonth.data?.items ?? []).map((s) => s.localDate))}
        selected={day}
        onMonth={(next) => {
          setMonth(next);
          setDay(null);
        }}
        onSelect={(next) => setDay(next === day ? null : next)}
      />
      <LoadState load={list}>
        {(page) => {
          const shown = day
            ? (inMonth.data?.items ?? []).filter((s) => s.localDate === day)
            : [...page.items, ...more];
          if (!shown.length) {
            return (
              <StateBlock
                title="Тренувань немає"
                text={
                  variantId || programId
                    ? "За цим фільтром нічого не знайдено."
                    : "Після першого завершеного тренування воно з’явиться тут. Записи з таблиці можна імпортувати в налаштуваннях."
                }
              />
            );
          }
          return (
            <ul className="flex flex-col gap-2">
              {shown.map((s) => (
                <li key={s.id}>
                  <SessionLink session={s} />
                </li>
              ))}
            </ul>
          );
        }}
      </LoadState>
      {error && <Notice tone="danger">{error}</Notice>}
      {cursor && !day && (
        <Button
          size="lg"
          disabled={busy}
          onPress={() =>
            void run(async () => {
              const next = await listSessions({ ...filter, cursor });
              setMore((old) => [...old, ...next.items]);
              setCursor(next.nextCursor);
            })
          }
        >
          Показати ще
        </Button>
      )}
    </TabPage>
  );
}

function SessionLink({ session }: { session: SessionHeader }) {
  const { summary } = session;
  return (
    <Link href={`/history/${session.id}`} className="block rounded-card bg-card p-4 active:opacity-70">
      <span className="flex items-baseline justify-between gap-3">
        <span className="font-heading text-title font-bold">{session.name}</span>
        <span className="flex-none text-note text-muted">{longDate(session.localDate)}</span>
      </span>
      <span className="block text-note text-muted">
        {[
          setsCount(summary.workSets),
          summary.plannedSets > 0 && `план ${summary.plannedDone} з ${summary.plannedSets}`,
          session.durationS && minutes(session.durationS),
          session.source === "import" && "з таблиці",
        ]
          .filter(Boolean)
          .join(" · ")}
      </span>
      <span className="mt-1 line-clamp-2 block text-note">{session.exerciseNames.join(", ")}</span>
    </Link>
  );
}
