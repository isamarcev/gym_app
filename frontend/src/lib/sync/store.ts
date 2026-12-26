/**
 * IndexedDB storage of an open workout: the last server state and the queue of
 * events that the server has not confirmed yet.
 */

import type { Session, SessionEvent } from "@/lib/types";

export interface QueuedEvent {
  /** Idempotency key: a repeat after a lost response is the same request. */
  key: string;
  sessionId: string;
  event: SessionEvent;
  /** Order of the queue; assigned by the database. */
  seq?: number;
}

const NAME = "gymlog";
const VERSION = 1;

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(NAME, VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      db.createObjectStore("sessions", { keyPath: "id" });
      const queue = db.createObjectStore("queue", { keyPath: "seq", autoIncrement: true });
      queue.createIndex("sessionId", "sessionId");
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function run<T>(
  mode: IDBTransactionMode,
  work: (tx: IDBTransaction) => IDBRequest<T> | void,
): Promise<T | undefined> {
  const db = await open();
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(["sessions", "queue"], mode);
      const request = work(tx);
      // why oncomplete, not the request's success: only a completed
      // transaction is on disk, and the UI must not promise earlier.
      tx.oncomplete = () => resolve(request ? request.result : undefined);
      tx.onerror = () => reject(tx.error);
      tx.onabort = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}

export async function loadLocal(
  sessionId: string,
): Promise<{ session: Session | null; queue: QueuedEvent[] }> {
  const session = await run<Session>("readonly", (tx) =>
    tx.objectStore("sessions").get(sessionId),
  );
  const queue = await run<QueuedEvent[]>("readonly", (tx) =>
    tx.objectStore("queue").index("sessionId").getAll(sessionId),
  );
  return {
    session: session ?? null,
    queue: (queue ?? []).sort((a, b) => (a.seq ?? 0) - (b.seq ?? 0)),
  };
}

export async function enqueue(item: QueuedEvent): Promise<QueuedEvent> {
  const seq = await run<IDBValidKey>("readwrite", (tx) => tx.objectStore("queue").add(item));
  return { ...item, seq: Number(seq) };
}

/** Store the confirmed state and drop its event in one transaction. */
export async function acknowledge(session: Session, done?: QueuedEvent): Promise<void> {
  await run("readwrite", (tx) => {
    tx.objectStore("sessions").put(session);
    if (done?.seq !== undefined) tx.objectStore("queue").delete(done.seq);
  });
}

export async function dropEvents(items: QueuedEvent[]): Promise<void> {
  await run("readwrite", (tx) => {
    for (const item of items) {
      if (item.seq !== undefined) tx.objectStore("queue").delete(item.seq);
    }
  });
}

/** Forget a closed workout once everything has been delivered. */
export async function forget(sessionId: string): Promise<void> {
  await run("readwrite", (tx) => {
    tx.objectStore("sessions").delete(sessionId);
  });
}

export async function pendingCount(): Promise<number> {
  try {
    return (await run<number>("readonly", (tx) => tx.objectStore("queue").count())) ?? 0;
  } catch {
    return 0;
  }
}

export async function clearAll(): Promise<void> {
  await run("readwrite", (tx) => {
    tx.objectStore("sessions").clear();
    tx.objectStore("queue").clear();
  });
}
