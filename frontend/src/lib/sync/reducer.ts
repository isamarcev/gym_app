/**
 * Optimistic copy of the backend's session rules
 * (`backend/src/gymlog/domain/entities/session.py`).
 *
 * It only predicts what the server will answer: the confirmed state always
 * comes from the server, and the screen shows it with the queue replayed on top.
 */

import { isTimed } from "@/lib/format";
import type {
  Exercise,
  Result,
  Session,
  SessionEvent,
  SessionItem,
  SessionSet,
  SetKind,
} from "@/lib/types";

const EMPTY: Result = { loadKg: null, loadUnknown: false, reps: null, seconds: null, rir: null };

function mapSet(session: Session, id: string, change: (row: SessionSet) => SessionSet): Session {
  return {
    ...session,
    items: session.items.map((item) =>
      item.sets.some((s) => s.id === id)
        ? { ...item, sets: item.sets.map((s) => (s.id === id ? change(s) : s)) }
        : item,
    ),
  };
}

function newSet(id: string, position: number, kind: SetKind, draft: Result): SessionSet {
  return {
    id,
    position,
    kind,
    status: "pending",
    planned: null,
    draft,
    actual: null,
    confirmedAt: null,
  };
}

function newItem(id: string, exercise: Exercise, position: number, sets: SessionSet[]): SessionItem {
  return {
    id,
    variantId: exercise.id,
    name: exercise.name,
    mode: exercise.mode,
    countMode: exercise.countMode,
    equipmentKey: exercise.equipmentKey,
    stepKg: exercise.stepKg,
    position,
    restS: null,
    note: null,
    planNote: null,
    alternatives: [],
    templateItemKey: null,
    replacesItemId: null,
    previous: null,
    sets,
  };
}

const workKind = (exercise: Exercise): SetKind =>
  exercise.mode === "cardio" ? "cardio" : "work";

export function applyEvent(
  session: Session,
  event: SessionEvent,
  exercises: Map<string, Exercise>,
): Session {
  switch (event.type) {
    case "edit_draft":
      return mapSet(session, event.setId, (s) => ({ ...s, draft: event.draft }));
    case "confirm_set":
      return mapSet(session, event.setId, (s) => ({ ...s, status: "done", actual: event.actual }));
    case "correct_result":
      return mapSet(session, event.setId, (s) => ({ ...s, status: "done", actual: event.actual }));
    case "undo_set":
      return mapSet(session, event.setId, (s) => ({
        ...s,
        status: "pending",
        draft: s.actual ?? s.draft,
        actual: null,
      }));
    case "skip_set":
      return mapSet(session, event.setId, (s) => ({ ...s, status: "skipped" }));
    case "add_set":
      return {
        ...session,
        items: session.items.map((item) =>
          item.id === event.itemId
            ? {
                ...item,
                sets: [
                  ...item.sets,
                  newSet(event.setId, item.sets.length, event.kind, event.draft),
                ],
              }
            : item,
        ),
      };
    case "add_item": {
      const exercise = exercises.get(event.variantId);
      if (!exercise) return session;
      const sets = event.setIds.map((id, i) => newSet(id, i, workKind(exercise), EMPTY));
      return {
        ...session,
        items: [...session.items, newItem(event.itemId, exercise, session.items.length, sets)],
      };
    }
    case "replace_item":
      return replaceItem(session, event, exercises);
    case "reorder_items": {
      const order = new Map(event.itemIds.map((id, index) => [id, index]));
      return {
        ...session,
        items: session.items
          .map((item) => ({ ...item, position: order.get(item.id) ?? item.position }))
          .sort((a, b) => a.position - b.position),
      };
    }
    case "edit_note":
      return event.itemId === null
        ? { ...session, note: event.note }
        : {
            ...session,
            items: session.items.map((item) =>
              item.id === event.itemId ? { ...item, note: event.note } : item,
            ),
          };
    // why unchanged: a workout is closed only when the server says so.
    case "finish":
    case "cancel":
      return session;
  }
}

function replaceItem(
  session: Session,
  event: Extract<SessionEvent, { type: "replace_item" }>,
  exercises: Map<string, Exercise>,
): Session {
  const exercise = exercises.get(event.variantId);
  const index = session.items.findIndex((item) => item.id === event.itemId);
  if (!exercise || index < 0) return session;
  const old = session.items[index];
  const open = old.sets.filter((s) => s.status === "pending");
  const sameMeasure = isTimed(old.mode) === isTimed(exercise.mode);
  const sets = event.setIds.map((id, i) => {
    const goal = sameMeasure ? open[i]?.planned : null;
    const kind = open[i]?.kind === "warmup" ? "warmup" : workKind(exercise);
    return newSet(id, i, kind, {
      ...EMPTY,
      reps: goal?.repsTarget ?? goal?.repsMax ?? null,
      seconds: goal?.seconds ?? null,
    });
  });
  const card = {
    ...newItem(event.newItemId, exercise, 0, sets),
    replacesItemId: old.id,
    restS: old.restS,
  };
  const closed: SessionItem = {
    ...old,
    sets: old.sets.map((s) => (s.status === "pending" ? { ...s, status: "replaced" } : s)),
  };
  const items = [...session.items];
  items.splice(index, 1, closed, card);
  return { ...session, items: items.map((item, position) => ({ ...item, position })) };
}
