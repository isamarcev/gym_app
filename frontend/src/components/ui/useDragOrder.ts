"use client";

import { useRef, useState } from "react";

/**
 * Drag a list row by its handle with a finger or a mouse.
 *
 * Pointer events, because HTML drag-and-drop does not work on touch screens.
 * The up/down buttons do the same for keyboards and screen readers.
 */
export function useDragOrder(onMove: (from: number, to: number) => void) {
  const rows = useRef<(HTMLElement | null)[]>([]);
  const [dragging, setDragging] = useState<number | null>(null);
  const current = useRef<number | null>(null);

  const targetAt = (y: number): number => {
    const boxes = rows.current.filter((r) => r !== null).map((r) => r.getBoundingClientRect());
    const index = boxes.findIndex((box) => y < box.top + box.height / 2);
    return index < 0 ? boxes.length - 1 : index;
  };

  return {
    dragging,
    rowRef: (index: number) => (node: HTMLElement | null) => {
      rows.current[index] = node;
      if (node === null) rows.current.length = Math.min(rows.current.length, index);
    },
    handle: (index: number) => ({
      style: { touchAction: "none" as const },
      onPointerDown: (event: React.PointerEvent) => {
        event.currentTarget.setPointerCapture(event.pointerId);
        current.current = index;
        setDragging(index);
      },
      onPointerUp: (event: React.PointerEvent) => {
        const from = current.current;
        current.current = null;
        setDragging(null);
        if (from === null) return;
        const over = targetAt(event.clientY);
        if (over !== from) onMove(from, over);
      },
      onPointerCancel: () => {
        current.current = null;
        setDragging(null);
      },
    }),
  };
}

export function moved<T>(list: T[], from: number, to: number): T[] {
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}
