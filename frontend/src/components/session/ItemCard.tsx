"use client";

import { ActiveSet } from "@/components/session/ActiveSet";
import { Button, IconButton } from "@/components/ui/controls";
import { Icon } from "@/components/ui/icons";
import { cn } from "@/lib/cn";
import {
  kg,
  LOAD_UNIT,
  MODE_LABEL,
  plannedText,
  planText,
  resultsText,
  resultText,
  seconds,
  shortDate,
} from "@/lib/format";
import type { ResultInput, SessionItem, SessionSet } from "@/lib/types";

const STATUS: Record<SessionSet["status"], string> = {
  pending: "Попереду",
  done: "Готово",
  skipped: "Пропущено",
  replaced: "Замінено",
};

/** "Розминка 1" / "Підхід 2": numbered within its own kind. */
export function setLabel(item: SessionItem, row: SessionSet): string {
  const same = item.sets.filter((s) => s.kind === row.kind);
  const number = same.findIndex((s) => s.id === row.id) + 1;
  if (row.kind === "warmup") return `Розминка ${number}`;
  return row.kind === "cardio" ? `Кардіо ${number}` : `Підхід ${number}`;
}

export interface CardActions {
  onToggle: () => void;
  onActivate: (setId: string) => void;
  onDraft: (setId: string, draft: ResultInput) => void;
  onConfirm: (item: SessionItem, row: SessionSet, actual: ResultInput) => void;
  onSkip: (setId: string) => void;
  onUndo: (setId: string) => void;
  onAddSet: (item: SessionItem) => void;
  onReplace: (item: SessionItem) => void;
  onNote: (item: SessionItem) => void;
  onAsPrevious: (item: SessionItem) => void;
}

export function ItemCard({
  item,
  open,
  activeSetId,
  actions,
}: {
  item: SessionItem;
  open: boolean;
  activeSetId: string | null;
  actions: CardActions;
}) {
  const done = item.sets.filter((s) => s.status === "done");
  const pending = item.sets.some((s) => s.status === "pending");
  const planned = item.sets.flatMap((s) => (s.planned ? [s.planned] : []));

  return (
    <section
      aria-label={item.name}
      className={cn("rounded-card bg-card", !pending && !open && "opacity-75")}
    >
      <button
        type="button"
        aria-expanded={open}
        onClick={actions.onToggle}
        className="flex min-h-16 w-full items-center gap-3 px-4 py-3 text-left"
      >
        <span className="min-w-0 flex-1">
          <span className="block text-[18px] leading-tight font-bold">{item.name}</span>
          <span className="block pt-0.5 text-note text-muted">
            {done.length > 0 && !open
              ? resultsText(done.map((s) => ({ ...s.actual!, kind: s.kind })))
              : MODE_LABEL[item.mode]}
          </span>
        </span>
        <span
          className={cn(
            "flex h-8 min-w-12 flex-none items-center justify-center gap-1 rounded-full px-2 font-heading text-copy font-bold",
            pending ? "bg-surface" : "bg-done-soft text-done",
          )}
        >
          {!pending && <Icon name="check" size={16} />}
          {done.length}/{item.sets.filter((s) => s.status !== "replaced").length}
        </span>
      </button>

      {open && (
        <div className="flex flex-col gap-2 px-3 pb-3">
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 px-1 text-note">
            <dt className="text-muted">План</dt>
            <dd>
              {planned.length ? planText(planned) : "поза планом"}
              {item.restS ? ` · відпочинок ${seconds(item.restS)}` : ""}
            </dd>
            <dt className="text-muted">Минулого разу</dt>
            <dd>
              {item.previous
                ? `${shortDate(item.previous.date)}: ${resultsText(item.previous.sets)}`
                : "ще не було"}
            </dd>
            {(item.planNote || item.note) && (
              <>
                <dt className="text-muted">Нотатка</dt>
                <dd className="whitespace-pre-wrap">
                  {[item.planNote, item.note].filter(Boolean).join("\n")}
                </dd>
              </>
            )}
          </dl>
          {item.sets.map((row) =>
            row.id === activeSetId && row.status === "pending" ? (
              <ActiveSet
                key={row.id}
                item={item}
                row={row}
                label={setLabel(item, row)}
                neighbour={done[done.length - 1]?.actual ?? null}
                onDraft={(draft) => actions.onDraft(row.id, draft)}
                onConfirm={(actual) => actions.onConfirm(item, row, actual)}
                onSkip={() => actions.onSkip(row.id)}
              />
            ) : (
              <SetRow key={row.id} item={item} row={row} actions={actions} />
            ),
          )}
          <div className="flex flex-wrap gap-2 pt-1">
            <Button icon="plus" onPress={() => actions.onAddSet(item)}>
              Підхід
            </Button>
            {pending && (
              <Button icon="swap" onPress={() => actions.onReplace(item)}>
                Замінити
              </Button>
            )}
            <Button icon="note" onPress={() => actions.onNote(item)}>
              Нотатка
            </Button>
            {pending && item.previous && (
              <Button icon="history" onPress={() => actions.onAsPrevious(item)}>
                Як минулого разу
              </Button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function SetRow({
  item,
  row,
  actions,
}: {
  item: SessionItem;
  row: SessionSet;
  actions: CardActions;
}) {
  const mark = row.kind === "warmup" ? "Р" : String(
    item.sets.filter((s) => s.kind === row.kind).findIndex((s) => s.id === row.id) + 1,
  );
  const plan = row.planned ? plannedText(row.planned) : null;
  const body = (
    <>
      <span
        aria-label={setLabel(item, row)}
        className="w-6 flex-none text-center font-heading text-copy font-bold text-muted"
      >
        {mark}
      </span>
      {row.status === "done" && row.actual ? (
        <span className="min-w-0 flex-1">
          <span className="font-heading text-[20px] font-bold">{resultText(row.actual)}</span>
          {row.actual.loadKg !== null && (
            <span className="text-mini text-muted"> {LOAD_UNIT[item.mode]}</span>
          )}
          {row.actual.rir !== null && (
            <span className="text-note text-muted"> · запас {row.actual.rir}</span>
          )}
        </span>
      ) : (
        <span className="min-w-0 flex-1 text-copy text-muted">
          {row.status === "pending"
            ? (plan ?? (row.draft?.loadKg ? `${kg(row.draft.loadKg)} ${LOAD_UNIT[item.mode]}` : "Без плану"))
            : STATUS[row.status]}
        </span>
      )}
    </>
  );
  const frame = "flex min-h-12 w-full items-center gap-2 rounded-field px-2 text-left";
  if (row.status === "pending") {
    return (
      <button
        type="button"
        onClick={() => actions.onActivate(row.id)}
        className={cn(frame, "border border-line active:bg-surface")}
      >
        {body}
        <span className="pr-2 text-muted">
          <Icon name="next" size={18} />
        </span>
      </button>
    );
  }
  return (
    <div className={cn(frame, row.status === "done" ? "bg-done-soft" : "bg-surface/60")}>
      {body}
      {row.status === "done" && plan && <span className="text-mini text-muted">план {plan}</span>}
      {row.status !== "replaced" && (
        <IconButton
          icon="undo"
          label={`${setLabel(item, row)}: ${row.status === "done" ? "виправити" : "повернути"}`}
          onPress={() => actions.onUndo(row.id)}
        />
      )}
    </div>
  );
}
