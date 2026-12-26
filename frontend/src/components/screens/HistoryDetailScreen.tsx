"use client";

import { Card, IconButton } from "@/components/ui/controls";
import { setLabel } from "@/components/session/ItemCard";
import { cn } from "@/lib/cn";
import {
  LOAD_UNIT,
  longDate,
  minutes,
  plannedText,
  planText,
  resultText,
  seconds,
} from "@/lib/format";
import type { Session, SessionItem, SessionSet } from "@/lib/types";

const CLOSED: Record<string, string> = {
  skipped: "пропущено",
  replaced: "замінено",
  pending: "не закрито",
};

export function HistoryDetailScreen({
  session,
  onCorrect,
}: {
  session: Session;
  onCorrect: (item: SessionItem, row: SessionSet) => void;
}) {
  const { summary } = session;
  const facts = [
    { label: "Час", value: session.durationS ? minutes(session.durationS) : "—" },
    { label: "Робочих підходів", value: String(summary.workSets) },
    {
      label: "За планом",
      value: summary.plannedSets ? `${summary.plannedDone} з ${summary.plannedSets}` : "—",
    },
    {
      label: "У діапазоні",
      value: summary.plannedSets ? `${summary.inRange} з ${summary.plannedSets}` : "—",
    },
    ...(summary.cardioSeconds ? [{ label: "Кардіо", value: seconds(summary.cardioSeconds) }] : []),
    ...(summary.extraSets ? [{ label: "Понад план", value: String(summary.extraSets) }] : []),
    ...(summary.substitutedSets
      ? [{ label: "На заміні", value: String(summary.substitutedSets) }]
      : []),
  ];
  const notes = [
    session.wellbeing && `Самопочуття: ${session.wellbeing} з 5`,
    session.kneeNote && `Праве коліно: ${session.kneeNote}`,
    session.note,
  ].filter(Boolean);
  return (
    <>
      <p className="text-copy text-muted">
        {longDate(session.localDate)}
        {session.programName ? ` · ${session.programName}, версія ${session.revisionNo}` : ""}
        {session.source === "import" ? " · з таблиці" : ""}
      </p>
      <Card>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-4">
          {facts.map((f) => (
            <div key={f.label}>
              <dt className="text-mini text-muted">{f.label}</dt>
              <dd className="font-heading text-title font-bold">{f.value}</dd>
            </div>
          ))}
        </dl>
        {notes.length > 0 && (
          <p className="border-t border-line pt-3 mt-3 text-copy whitespace-pre-wrap">
            {notes.join("\n")}
          </p>
        )}
      </Card>
      {session.items.map((item) => (
        <Card key={item.id} className="flex flex-col gap-1">
          <h2 className="text-[18px] leading-tight font-bold">{item.name}</h2>
          <p className="pb-1 text-note text-muted">
            {item.sets.some((s) => s.planned)
              ? `План ${planText(item.sets.flatMap((s) => (s.planned ? [s.planned] : [])))}`
              : item.replacesItemId
                ? "Заміна"
                : "Поза планом"}
          </p>
          {item.sets.map((row) => (
            <div
              key={row.id}
              className="flex min-h-11 items-center gap-2 border-t border-line text-copy"
            >
              <span className="w-20 flex-none text-note text-muted">{setLabel(item, row)}</span>
              <span className={cn("flex-1 whitespace-nowrap", !row.actual && "text-muted")}>
                {row.actual ? (
                  <>
                    <b className="font-heading text-[19px]">{resultText(row.actual)}</b>
                    {row.actual.loadKg !== null && (
                      <span className="text-mini text-muted"> {LOAD_UNIT[item.mode]}</span>
                    )}
                    {row.actual.rir !== null && (
                      <span className="text-note text-muted"> · запас {row.actual.rir}</span>
                    )}
                  </>
                ) : (
                  CLOSED[row.status]
                )}
              </span>
              {row.planned && (
                <span className="text-mini text-muted">план {plannedText(row.planned)}</span>
              )}
              {(row.status === "done" || row.status === "skipped") && (
                <IconButton
                  icon="note"
                  label={`${setLabel(item, row)}: виправити`}
                  onPress={() => onCorrect(item, row)}
                />
              )}
            </div>
          ))}
          {item.note && <p className="pt-1 text-note text-muted">{item.note}</p>}
        </Card>
      ))}
    </>
  );
}
