"use client";

import { useEffect, useMemo, useState } from "react";
import { ExercisePicker } from "@/components/exercise/ExercisePicker";
import { ItemCard, type CardActions } from "@/components/session/ItemCard";
import {
  FinishSheet,
  NoteSheet,
  PreviousSheet,
  ReorderSheet,
} from "@/components/session/sheets";
import { Button, IconButton, Notice, StateBlock } from "@/components/ui/controls";
import { Sheet } from "@/components/ui/Sheet";
import { cn } from "@/lib/cn";
import { newId } from "@/lib/api";
import { clock, resultsText } from "@/lib/format";
import type { SyncState } from "@/lib/sync/useLiveSession";
import type { Exercise, Session, SessionEvent, SessionItem } from "@/lib/types";

const DEFAULT_SETS = 3;

type Overlay =
  | { kind: "menu" }
  | { kind: "finish" }
  | { kind: "cancel" }
  | { kind: "reorder" }
  | { kind: "add" }
  | { kind: "session_note" }
  | { kind: "note" | "replace" | "previous"; itemId: string };

/** The next open row after `current`, else the first open one. */
function nextOpen(session: Session, current: string | null): string | null {
  const rows = session.items.flatMap((item) => item.sets);
  const from = rows.findIndex((r) => r.id === current);
  if (from >= 0 && rows[from].status === "pending") return current;
  return (
    rows.slice(from + 1).find((r) => r.status === "pending")?.id ??
    rows.find((r) => r.status === "pending")?.id ??
    null
  );
}

export interface SessionScreenProps {
  session: Session;
  sync: SyncState;
  pending: number;
  storageFailed: boolean;
  closing: boolean;
  exercises: Exercise[];
  rest: { left: number | null; extend: () => void; stop: () => void };
  dispatch: (event: SessionEvent) => void;
  onConfirmed: (item: SessionItem, restS: number | null) => void;
  onExerciseCreated: (exercise: Exercise) => void;
  onRetry: () => void;
  onTakeServer: () => void;
  onKeepMine: () => void;
}

export function SessionScreen(props: SessionScreenProps) {
  const { session, dispatch, exercises } = props;
  const [chosen, setChosen] = useState<string | null>(null);
  const [toggled, setToggled] = useState<Record<string, boolean>>({});
  const [overlay, setOverlay] = useState<Overlay | null>(null);
  const close = () => setOverlay(null);

  const activeSetId = useMemo(() => nextOpen(session, chosen), [session, chosen]);
  const activeItemId = session.items.find((i) => i.sets.some((s) => s.id === activeSetId))?.id;
  const rows = session.items.flatMap((i) => i.sets).filter((s) => s.status !== "replaced");
  const closedRows = rows.filter((s) => s.status !== "pending").length;

  const actionsFor = (item: SessionItem, open: boolean): CardActions => ({
    onToggle: () => setToggled((old) => ({ ...old, [item.id]: !open })),
    onActivate: setChosen,
    onDraft: (setId, draft) => dispatch({ type: "edit_draft", setId, draft }),
    onConfirm: (card, row, actual) => {
      setChosen(row.id);
      setToggled({});
      dispatch({ type: "confirm_set", setId: row.id, actual });
      props.onConfirmed(card, row.planned?.restS ?? card.restS);
    },
    onSkip: (setId) => {
      setChosen(setId);
      dispatch({ type: "skip_set", setId });
    },
    onUndo: (setId) => {
      setChosen(setId);
      dispatch({ type: "undo_set", setId });
    },
    onAddSet: (card) => {
      const last = card.sets[card.sets.length - 1];
      const from = last?.actual ?? last?.draft;
      const setId = newId();
      dispatch({
        type: "add_set",
        itemId: card.id,
        setId,
        kind: card.mode === "cardio" ? "cardio" : "work",
        draft: {
          loadKg: from?.loadKg ?? null,
          loadUnknown: from?.loadUnknown ?? false,
          reps: from?.reps ?? null,
          seconds: from?.seconds ?? null,
          rir: null,
        },
      });
    },
    onReplace: (card) => setOverlay({ kind: "replace", itemId: card.id }),
    onNote: (card) => setOverlay({ kind: "note", itemId: card.id }),
    onAsPrevious: (card) => setOverlay({ kind: "previous", itemId: card.id }),
  });

  const target =
    overlay && "itemId" in overlay ? session.items.find((i) => i.id === overlay.itemId) : undefined;

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[560px] flex-col">
      <header className="pt-safe sticky top-0 z-10 bg-canvas px-4 pb-2">
        <div className="flex items-center pt-2 justify-between gap-2">
          <div className="min-w-0">
            <h1 className="truncate font-heading text-title font-bold">{session.name}</h1>
            <p className="flex gap-2 text-note text-muted">
              <Elapsed since={session.startedAt} />
              <SyncLabel sync={props.sync} pending={props.pending} />
            </p>
          </div>
          <div className="flex flex-none items-center">
            <Button onPress={() => setOverlay({ kind: "finish" })}>Завершити</Button>
            <IconButton icon="more" label="Ще дії" onPress={() => setOverlay({ kind: "menu" })} />
          </div>
        </div>
        <div
          role="progressbar"
          aria-label="Закрито підходів"
          aria-valuenow={closedRows}
          aria-valuemax={rows.length}
          className="mt-2 flex gap-0.5"
        >
          {rows.map((row) => (
            <span
              key={row.id}
              className={cn(
                "h-1.5 flex-1 rounded-full",
                row.status === "done"
                  ? "bg-done"
                  : row.id === activeSetId
                    ? "bg-primary"
                    : "bg-surface",
              )}
            />
          ))}
        </div>
      </header>

      <main className="flex flex-1 flex-col gap-3 px-3 pt-1 pb-36">
        {props.storageFailed && (
          <Notice tone="danger">
            Пам’ять телефона недоступна. Не закривайте застосунок, доки все не надішлеться.
          </Notice>
        )}
        <SyncProblem {...props} />
        {session.items.length === 0 && (
          <StateBlock
            title="Вільне тренування"
            text="Додайте першу вправу. На програму це тренування не вплине."
            action={{ label: "Додати вправу", onPress: () => setOverlay({ kind: "add" }) }}
          />
        )}
        {session.items.map((item) => {
          const open = toggled[item.id] ?? item.id === activeItemId;
          return (
            <ItemCard
              key={item.id}
              item={item}
              open={open}
              activeSetId={activeSetId}
              actions={actionsFor(item, open)}
            />
          );
        })}
        {session.items.length > 0 && (
          <Button icon="plus" size="lg" onPress={() => setOverlay({ kind: "add" })}>
            Додати вправу
          </Button>
        )}
        {session.items.length > 0 && !activeSetId && (
          <Button tone="primary" size="lg" onPress={() => setOverlay({ kind: "finish" })}>
            Завершити тренування
          </Button>
        )}
      </main>

      {props.rest.left !== null && (
        <RestBar left={props.rest.left} onExtend={props.rest.extend} onStop={props.rest.stop} />
      )}

      {overlay?.kind === "menu" && (
        <Sheet title="Тренування" onClose={close}>
          <Button icon="note" onPress={() => setOverlay({ kind: "session_note" })}>
            Нотатка до тренування
          </Button>
          {session.items.length > 1 && (
            <Button icon="swap" onPress={() => setOverlay({ kind: "reorder" })}>
              Змінити порядок вправ
            </Button>
          )}
          <Button tone="danger" icon="trash" onPress={() => setOverlay({ kind: "cancel" })}>
            Скасувати тренування
          </Button>
        </Sheet>
      )}
      {overlay?.kind === "cancel" && (
        <Sheet
          title="Скасувати тренування?"
          onClose={close}
          footer={
            <Button
              tone="danger"
              size="lg"
              disabled={props.closing}
              onPress={() => dispatch({ type: "cancel" })}
            >
              Так, скасувати
            </Button>
          }
        >
          <p className="text-copy text-muted">
            Записані підходи не потраплять в історію. День програми лишиться відкритим.
          </p>
        </Sheet>
      )}
      {overlay?.kind === "finish" && (
        <FinishSheet
          session={session}
          waiting={props.closing}
          onClose={close}
          onFinish={dispatch}
          onCancelSession={() => dispatch({ type: "cancel" })}
        />
      )}
      {overlay?.kind === "session_note" && (
        <NoteSheet
          title="Нотатка до тренування"
          initial={session.note}
          onClose={close}
          onSave={(note) => {
            dispatch({ type: "edit_note", itemId: null, note });
            close();
          }}
        />
      )}
      {overlay?.kind === "reorder" && (
        <ReorderSheet
          items={session.items}
          onClose={close}
          onSave={(itemIds) => {
            dispatch({ type: "reorder_items", itemIds });
            close();
          }}
        />
      )}
      {overlay?.kind === "note" && target && (
        <NoteSheet
          title={target.name}
          initial={target.note}
          onClose={close}
          onSave={(note) => {
            dispatch({ type: "edit_note", itemId: target.id, note });
            close();
          }}
        />
      )}
      {overlay?.kind === "previous" && target && (
        <PreviousSheet
          item={target}
          onClose={close}
          onApply={(events) => {
            events.forEach(dispatch);
            close();
          }}
        />
      )}
      {(overlay?.kind === "add" || (overlay?.kind === "replace" && target)) && (
        <ExercisePicker
          title={overlay.kind === "add" ? "Додати вправу" : `Замість «${target?.name}»`}
          exercises={exercises}
          suggested={target?.alternatives}
          exclude={target?.variantId}
          onCreated={props.onExerciseCreated}
          onClose={close}
          onPick={(exercise) => {
            const count =
              target?.sets.filter((s) => s.status === "pending").length ??
              (exercise.mode === "cardio" ? 1 : DEFAULT_SETS);
            const setIds = Array.from({ length: count }, newId);
            const itemId = newId();
            dispatch(
              target
                ? {
                    type: "replace_item",
                    itemId: target.id,
                    newItemId: itemId,
                    variantId: exercise.id,
                    setIds,
                  }
                : { type: "add_item", itemId, variantId: exercise.id, setIds },
            );
            setChosen(setIds[0]);
            setToggled({});
            close();
          }}
        />
      )}
    </div>
  );
}

function Elapsed({ since }: { since: string }) {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return <span>{now === null ? "00:00" : clock((now - Date.parse(since)) / 1000)}</span>;
}

function SyncLabel({ sync, pending }: { sync: SyncState; pending: number }) {
  if (sync.kind === "synced" && !pending) return <span role="status">Збережено</span>;
  if (sync.kind === "sending" || sync.kind === "synced") return <span role="status">Зберігаю…</span>;
  return (
    <span role="status" className="font-semibold whitespace-nowrap text-danger">
      Не надіслано {pending}
    </span>
  );
}

function SyncProblem(props: SessionScreenProps) {
  const { sync, session } = props;
  if (sync.kind === "offline" && props.pending > 0) {
    return (
      <Notice>
        Немає зв’язку. Продовжуйте: записи зберігаються на телефоні й надішлються самі.
      </Notice>
    );
  }
  if (sync.kind === "signed_out") {
    return (
      <Notice tone="danger">
        <p>{sync.message}. Невідправлені записи лишаться на телефоні.</p>
        <Button onPress={props.onRetry}>Спробувати ще раз</Button>
      </Notice>
    );
  }
  if (sync.kind === "rejected") {
    return (
      <Notice tone="danger">
        <p className="pb-2">Сервер не прийняв останню дію: {sync.message}</p>
        <Button onPress={props.onKeepMine}>Відкинути цю дію</Button>
      </Notice>
    );
  }
  if (sync.kind !== "conflict") return null;
  return (
    <Notice tone="danger">
      <p className="font-semibold">Тренування змінили в іншому вікні. Яку версію лишити?</p>
      <div className="grid grid-cols-2 gap-3 py-2 text-ink">
        <VersionSummary title="На цьому телефоні" session={session} />
        <VersionSummary title="На сервері" session={sync.server} />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button onPress={props.onKeepMine}>Додати мої дії до серверних</Button>
        <Button onPress={props.onTakeServer}>Взяти з сервера</Button>
      </div>
    </Notice>
  );
}

function VersionSummary({ title, session }: { title: string; session: Session }) {
  return (
    <div>
      <p className="font-semibold">{title}</p>
      {session.items.map((item) => {
        const done = item.sets.flatMap((s) => (s.actual ? [s.actual] : []));
        return done.length ? (
          <p key={item.id} className="text-mini">
            {item.name}: {resultsText(done)}
          </p>
        ) : null;
      })}
    </div>
  );
}

function RestBar({
  left,
  onExtend,
  onStop,
}: {
  left: number;
  onExtend: () => void;
  onStop: () => void;
}) {
  const over = left <= 0;
  return (
    <div
      className={cn(
        "pb-safe fixed inset-x-0 bottom-0 z-10",
        over ? "bg-done text-canvas" : "bg-ink text-canvas",
      )}
    >
      <div className="mx-auto flex max-w-[560px] items-center gap-2 px-4 py-2.5">
        <div className="flex-1" role="timer" aria-label="Відпочинок">
          <span className="block text-mini opacity-80">
            {over ? "Відпочинок закінчено" : "Відпочинок"}
          </span>
          <span className="block font-heading text-[30px] leading-none font-extrabold">
            {over ? `+${clock(-left)}` : clock(left)}
          </span>
        </div>
        <button
          type="button"
          onClick={onExtend}
          className="min-h-12 rounded-field border border-current/40 px-4 font-semibold"
        >
          +30 с
        </button>
        <button
          type="button"
          onClick={onStop}
          className="min-h-12 rounded-field border border-current/40 px-4 font-semibold"
        >
          {over ? "Сховати" : "Пропустити"}
        </button>
      </div>
    </div>
  );
}
