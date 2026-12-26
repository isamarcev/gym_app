"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BackendError, errorMessage, newId } from "@/lib/api";
import { getSession, sendEvent } from "@/lib/diary";
import { applyEvent } from "@/lib/sync/reducer";
import {
  acknowledge,
  dropEvents,
  enqueue,
  forget,
  loadLocal,
  type QueuedEvent,
} from "@/lib/sync/store";
import type { Exercise, Session, SessionEvent } from "@/lib/types";

const RETRY_MS = 4000;

export type SyncState =
  | { kind: "synced" }
  | { kind: "sending" }
  | { kind: "offline" }
  /** Another window changed the workout: the owner has to choose. */
  | { kind: "conflict"; server: Session }
  /** The server refused this particular event. */
  | { kind: "rejected"; message: string }
  | { kind: "signed_out"; message: string };

export interface LiveSession {
  session: Session | null;
  sync: SyncState;
  pending: number;
  storageFailed: boolean;
  /** A finish or a cancel waits for the server's word. */
  closing: boolean;
  loadError: string | null;
  dispatch: (event: SessionEvent) => void;
  retry: () => void;
  takeServer: () => void;
  keepMine: () => void;
}

/**
 * An open workout that survives a lost connection.
 *
 * Every action goes to IndexedDB first, then to the screen, then to the server,
 * strictly in order and against the last confirmed version.
 */
export function useLiveSession(id: string, exercises: Map<string, Exercise>): LiveSession {
  const [confirmed, setConfirmed] = useState<Session | null>(null);
  const [queue, setQueue] = useState<QueuedEvent[]>([]);
  const [sync, setSync] = useState<SyncState>({ kind: "synced" });
  const [storageFailed, setStorageFailed] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const confirmedRef = useRef<Session | null>(null);
  const queueRef = useRef<QueuedEvent[]>([]);
  const draining = useRef(false);
  const blocked = useRef(false);
  const alive = useRef(true);
  const writes = useRef<Promise<unknown>>(Promise.resolve());

  const commitQueue = useCallback((next: QueuedEvent[]) => {
    queueRef.current = next;
    setQueue(next);
  }, []);
  const commitSession = useCallback((next: Session) => {
    confirmedRef.current = next;
    setConfirmed(next);
  }, []);
  const persist = useCallback(async (work: () => Promise<unknown>) => {
    try {
      await work();
    } catch {
      setStorageFailed(true);
    }
  }, []);

  const drain = useCallback(async () => {
    if (draining.current || blocked.current) return;
    draining.current = true;
    try {
      while (alive.current && queueRef.current.length > 0 && confirmedRef.current) {
        const head = queueRef.current[0];
        setSync({ kind: "sending" });
        try {
          const next = await sendEvent(id, head.event, {
            key: head.key,
            version: confirmedRef.current.version,
          });
          await persist(() => acknowledge(next, head));
          commitSession(next);
          commitQueue(queueRef.current.slice(1));
          if (next.status !== "active") await persist(() => forget(id));
        } catch (cause) {
          if (!(cause instanceof BackendError) || cause.isTransient) {
            setSync({ kind: "offline" });
            return;
          }
          if (cause.status === 401 || cause.status === 403) {
            // why blocked: init data works once, so silent retries would only
            // burn the login limit. A reopened app starts over with new data.
            blocked.current = true;
            setSync({ kind: "signed_out", message: errorMessage(cause) });
            return;
          }
          if (cause.status === 412) {
            const server = await getSession(id).catch(() => null);
            if (!server) {
              setSync({ kind: "offline" });
              return;
            }
            blocked.current = true;
            setSync({ kind: "conflict", server });
            return;
          }
          blocked.current = true;
          setSync({ kind: "rejected", message: errorMessage(cause) });
          return;
        }
      }
      setSync({ kind: "synced" });
    } finally {
      draining.current = false;
    }
  }, [commitQueue, commitSession, id, persist]);

  useEffect(() => {
    alive.current = true;
    async function load() {
      const local = await loadLocal(id).catch(() => {
        setStorageFailed(true);
        return { session: null, queue: [] };
      });
      if (!alive.current) return;
      if (local.session && local.queue.length > 0) {
        // why no refetch: the queue was made against the stored version, and
        // a fresher state must surface as a conflict, not overwrite the input.
        commitSession(local.session);
        commitQueue(local.queue);
        void drain();
        return;
      }
      if (local.session) commitSession(local.session);
      try {
        const fresh = await getSession(id);
        if (!alive.current || queueRef.current.length > 0) return;
        commitSession(fresh);
        if (fresh.status === "active") await persist(() => acknowledge(fresh));
      } catch (cause) {
        if (local.session) setSync({ kind: "offline" });
        else setLoadError(errorMessage(cause));
      }
    }
    void load();
    const wake = () => {
      if (document.visibilityState === "visible") void drain();
    };
    window.addEventListener("online", wake);
    document.addEventListener("visibilitychange", wake);
    const timer = setInterval(wake, RETRY_MS);
    return () => {
      alive.current = false;
      window.removeEventListener("online", wake);
      document.removeEventListener("visibilitychange", wake);
      clearInterval(timer);
    };
  }, [commitQueue, commitSession, drain, id, persist]);

  const dispatch = useCallback(
    (event: SessionEvent) => {
      const item: QueuedEvent = { key: newId(), sessionId: id, event };
      // why a chain: two quick taps must reach the database in tap order.
      writes.current = writes.current.then(async () => {
        const stored = await enqueue(item).catch(() => {
          setStorageFailed(true);
          return item;
        });
        commitQueue([...queueRef.current, stored]);
        void drain();
      });
    },
    [commitQueue, drain, id],
  );

  const resume = useCallback(() => {
    blocked.current = false;
    void drain();
  }, [drain]);

  const takeServer = useCallback(() => {
    void (async () => {
      const dropped = queueRef.current;
      await persist(() => dropEvents(dropped));
      const server = await getSession(id).catch(() => null);
      if (!server) {
        setSync({ kind: "offline" });
        return;
      }
      await persist(() => acknowledge(server));
      commitSession(server);
      commitQueue(queueRef.current.filter((q) => !dropped.includes(q)));
      setSync({ kind: "synced" });
      resume();
    })();
  }, [commitQueue, commitSession, id, persist, resume]);

  const keepMine = useCallback(() => {
    if (sync.kind === "conflict") {
      const server = sync.server;
      void persist(() => acknowledge(server));
      commitSession(server);
    } else if (sync.kind === "rejected") {
      // Drop only the refused event; the rest is replayed against the server.
      const [head, ...rest] = queueRef.current;
      if (head) void persist(() => dropEvents([head]));
      commitQueue(rest);
    }
    resume();
  }, [commitQueue, commitSession, persist, resume, sync]);

  const session = useMemo(
    () =>
      confirmed && queue.reduce((state, q) => applyEvent(state, q.event, exercises), confirmed),
    [confirmed, queue, exercises],
  );

  return {
    session,
    sync,
    pending: queue.length,
    storageFailed,
    closing: queue.some((q) => q.event.type === "finish" || q.event.type === "cancel"),
    loadError,
    dispatch,
    retry: resume,
    takeServer,
    keepMine,
  };
}
