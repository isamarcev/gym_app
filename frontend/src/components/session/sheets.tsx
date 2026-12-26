"use client";

import { useState } from "react";
import { setLabel } from "@/components/session/ItemCard";
import { Button, Field, FIELD, IconButton, Notice, Segments } from "@/components/ui/controls";
import { Sheet } from "@/components/ui/Sheet";
import { resultText, setsCount } from "@/lib/format";
import type { KindResult, Result, Session, SessionEvent, SessionItem, SessionSet } from "@/lib/types";

export function NoteSheet({
  title,
  initial,
  onSave,
  onClose,
}: {
  title: string;
  initial: string | null;
  onSave: (note: string | null) => void;
  onClose: () => void;
}) {
  const [text, setText] = useState(initial ?? "");
  return (
    <Sheet
      title={title}
      onClose={onClose}
      footer={
        <Button tone="primary" size="lg" onPress={() => onSave(text.trim() || null)}>
          Зберегти
        </Button>
      }
    >
      <textarea
        className={`${FIELD} min-h-32 py-2`}
        aria-label="Нотатка"
        maxLength={2000}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
    </Sheet>
  );
}

export function ReorderSheet({
  items,
  onSave,
  onClose,
}: {
  items: SessionItem[];
  onSave: (ids: string[]) => void;
  onClose: () => void;
}) {
  const [order, setOrder] = useState(items);
  const move = (index: number, shift: 1 | -1) =>
    setOrder((old) => {
      const next = [...old];
      [next[index], next[index + shift]] = [next[index + shift], next[index]];
      return next;
    });
  return (
    <Sheet
      title="Порядок вправ"
      onClose={onClose}
      footer={
        <Button tone="primary" size="lg" onPress={() => onSave(order.map((i) => i.id))}>
          Зберегти порядок
        </Button>
      }
    >
      <ol className="overflow-hidden rounded-card bg-card">
        {order.map((item, index) => (
          <li key={item.id} className="flex items-center border-b border-line pl-4 last:border-0">
            <span className="flex-1 py-2 text-copy font-semibold">{item.name}</span>
            <IconButton
              icon="up"
              label={`${item.name}: вище`}
              disabled={index === 0}
              onPress={() => move(index, -1)}
            />
            <IconButton
              icon="down"
              label={`${item.name}: нижче`}
              disabled={index === order.length - 1}
              onPress={() => move(index, 1)}
            />
          </li>
        ))}
      </ol>
    </Sheet>
  );
}

/** Same number within the same kind; rows without a pair stay as they are. */
export function previousPairs(item: SessionItem): { row: SessionSet; previous: KindResult }[] {
  const seen: Record<string, number> = {};
  return item.sets.flatMap((row) => {
    const index = seen[row.kind] ?? 0;
    seen[row.kind] = index + 1;
    const previous = item.previous?.sets.filter((s) => s.kind === row.kind)[index];
    return row.status === "pending" && previous ? [{ row, previous }] : [];
  });
}

export function PreviousSheet({
  item,
  onApply,
  onClose,
}: {
  item: SessionItem;
  onApply: (events: SessionEvent[]) => void;
  onClose: () => void;
}) {
  const pairs = previousPairs(item);
  return (
    <Sheet
      title="Як минулого разу"
      onClose={onClose}
      footer={
        <Button
          tone="primary"
          size="lg"
          disabled={!pairs.length}
          onPress={() =>
            onApply(
              pairs.map(({ row, previous }) => ({
                type: "edit_draft",
                setId: row.id,
                draft: {
                  loadKg: previous.loadKg,
                  loadUnknown: previous.loadUnknown,
                  reps: previous.reps,
                  seconds: previous.seconds,
                  rir: null,
                },
              })),
            )
          }
        >
          Підставити
        </Button>
      }
    >
      {pairs.length ? (
        <>
          <p className="text-copy text-muted">
            Зміняться лише поля відкритих підходів. Виконані лишаться як є.
          </p>
          <ul className="overflow-hidden rounded-card bg-card">
            {pairs.map(({ row, previous }) => (
              <li
                key={row.id}
                className="flex min-h-12 items-center justify-between border-b border-line px-4 last:border-0"
              >
                <span>{setLabel(item, row)}</span>
                <span className="font-heading text-[18px] font-bold">
                  {row.draft ? `${resultText(row.draft as Result)} → ` : ""}
                  {resultText({ ...previous, kind: "work" })}
                </span>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="text-copy text-muted">
          Минулого разу не було підходів із такими самими номерами.
        </p>
      )}
    </Sheet>
  );
}

export function FinishSheet({
  session,
  waiting,
  onFinish,
  onCancelSession,
  onClose,
}: {
  session: Session;
  /** The finish is queued but the server has not answered yet. */
  waiting: boolean;
  onFinish: (event: Extract<SessionEvent, { type: "finish" }>) => void;
  onCancelSession: () => void;
  onClose: () => void;
}) {
  const [note, setNote] = useState(session.note ?? "");
  const [knee, setKnee] = useState("");
  const [wellbeing, setWellbeing] = useState("");
  const rows = session.items.flatMap((item) => item.sets);
  const done = rows.filter((r) => r.status === "done").length;
  const pending = rows.filter((r) => r.status === "pending").length;

  if (!done) {
    return (
      <Sheet
        title="Немає виконаних підходів"
        onClose={onClose}
        footer={
          <Button tone="danger" size="lg" disabled={waiting} onPress={onCancelSession}>
            Скасувати тренування
          </Button>
        }
      >
        <p className="text-copy text-muted">
          Таке тренування не потрапить в історію. День програми лишиться відкритим.
        </p>
      </Sheet>
    );
  }
  return (
    <Sheet
      title="Завершити тренування"
      onClose={onClose}
      footer={
        <Button
          tone="primary"
          size="lg"
          disabled={waiting}
          onPress={() =>
            onFinish({
              type: "finish",
              skipRemaining: pending > 0,
              note: note.trim() || null,
              wellbeing: wellbeing ? Number(wellbeing) : null,
              kneeNote: knee.trim() || null,
            })
          }
        >
          {waiting
            ? "Чекаю на сервер…"
            : pending
              ? "Пропустити решту й завершити"
              : "Завершити"}
        </Button>
      }
    >
      <p className="text-copy">
        Виконано {setsCount(done)}.{" "}
        {pending ? `Відкриті підходи (${pending}) буде позначено пропущеними.` : ""}
      </p>
      {waiting && (
        <Notice>Тренування закриється, щойно з’явиться зв’язок. Введене збережено на телефоні.</Notice>
      )}
      <Field label="Самопочуття">
        <Segments
          label="Самопочуття"
          value={wellbeing}
          onChange={(value) => setWellbeing(value === wellbeing ? "" : value)}
          options={[
            { value: "1", label: "1 погано" },
            { value: "2", label: "2" },
            { value: "3", label: "3" },
            { value: "4", label: "4" },
            { value: "5", label: "5 чудово" },
          ]}
        />
      </Field>
      <Field label="Праве коліно">
        <input className={FIELD} value={knee} maxLength={2000} onChange={(e) => setKnee(e.target.value)} />
      </Field>
      <Field label="Нотатка">
        <textarea
          className={`${FIELD} min-h-20 py-2`}
          maxLength={2000}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </Field>
    </Sheet>
  );
}
