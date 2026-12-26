"use client";

import { useCallback, useEffect, useState } from "react";

const KEY = "gymlog.rest";

function read(sessionId: string): number {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "null") as {
      sessionId: string;
      end: number;
    } | null;
    return raw?.sessionId === sessionId ? raw.end : 0;
  } catch {
    return 0;
  }
}

/**
 * Rest countdown to an absolute moment.
 *
 * The end time is stored, not the remainder, so the count stays right after the
 * phone was locked or the app was reopened.
 */
export function useRestTimer(sessionId: string) {
  const [end, setEnd] = useState(0);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => setEnd(read(sessionId)), [sessionId]);
  useEffect(() => {
    if (!end) return;
    const tick = () => setNow(Date.now());
    tick();
    const timer = setInterval(tick, 250);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [end]);

  const save = useCallback(
    (value: number) => {
      setEnd(value);
      setNow(Date.now());
      try {
        if (value) localStorage.setItem(KEY, JSON.stringify({ sessionId, end: value }));
        else localStorage.removeItem(KEY);
      } catch {
        // The countdown still works on this screen, it just will not survive a reload.
      }
    },
    [sessionId],
  );

  return {
    /** Seconds left; negative once the rest is over; null when idle. */
    left: end ? (end - now) / 1000 : null,
    start: useCallback((seconds: number) => save(Date.now() + seconds * 1000), [save]),
    extend: useCallback(() => save(Math.max(Date.now(), end) + 30_000), [end, save]),
    stop: useCallback(() => save(0), [save]),
  };
}
