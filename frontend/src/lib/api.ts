/**
 * Typed client for the backend API.
 *
 * All browser calls go same-origin through Next.js rewrites
 * (`/api/backend/*` → backend, see next.config.ts) — never call the backend
 * host directly. The session lives in an HttpOnly cookie; writes also carry the
 * CSRF token from `/me` and an idempotency key.
 */

import { initData } from "@/lib/telegram";
import type { Me } from "@/lib/types";

export interface ApiError {
  code: string;
  message: string;
  details?: Record<string, unknown>;
  fields?: { field: string; code: string }[];
}

export class BackendError extends Error {
  constructor(
    public readonly status: number,
    public readonly error: ApiError,
  ) {
    super(error.message);
    this.name = "BackendError";
  }

  /** No answer, or an answer that says nothing about the request itself. */
  get isTransient(): boolean {
    return this.status === 0 || this.status === 429 || this.status >= 500;
  }
}

const BASE = "/api/backend/v1";
const TIMEOUT_MS = 15_000;
let csrfToken = "";

export function newId(): string {
  return crypto.randomUUID();
}

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(`${BASE}${path}`, {
      ...init,
      credentials: "same-origin",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    throw new BackendError(0, { code: "network_error", message: "Немає з’єднання" });
  }
}

async function unwrap<T>(res: Response): Promise<T> {
  let body: { success?: boolean; data?: T; error?: ApiError };
  try {
    body = await res.json();
  } catch {
    // why 502 on an OK status: a proxy page instead of JSON is a transport
    // failure and must be retried, not treated as an answer.
    const status = res.ok ? 502 : res.status;
    throw new BackendError(status, { code: "unexpected_response", message: `HTTP ${res.status}` });
  }
  if (!res.ok || !body.success) {
    throw new BackendError(
      res.status,
      body.error ?? { code: "unknown", message: `HTTP ${res.status}` },
    );
  }
  return body.data as T;
}

export interface WriteOptions {
  /** Reuse the key to repeat the very same request. */
  key?: string;
  /** Version the change was made against. */
  version?: number;
}

function writeInit(method: string, body: unknown, options: WriteOptions): RequestInit {
  return {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken,
      "Idempotency-Key": options.key ?? newId(),
      ...(options.version === undefined ? {} : { "If-Match": `"${options.version}"` }),
    },
  };
}

let login: Promise<Me> | null = null;

/** Open the session: reuse the cookie, else exchange init data for one. */
export function authenticate(): Promise<Me> {
  login ??= openSession().finally(() => {
    login = null;
  });
  return login;
}

async function openSession(): Promise<Me> {
  const known = await fetchMe().catch((cause: unknown) => {
    if (cause instanceof BackendError && cause.status === 401) return null;
    throw cause;
  });
  if (known) return known;
  const signed = initData();
  // Without Telegram only the local dev backend has a login route.
  const res = signed
    ? await send("/auth/telegram", writeInit("POST", { initData: signed }, {}))
    : await send("/auth/dev", writeInit("POST", undefined, {}));
  if (!signed && res.status === 404) {
    throw new BackendError(401, { code: "auth.outside", message: "Відкрийте через бота" });
  }
  await unwrap(res);
  return fetchMe();
}

async function fetchMe(): Promise<Me> {
  const me = await unwrap<Me>(await send("/me", { method: "GET" }));
  csrfToken = me.csrfToken;
  return me;
}

async function withLogin<T>(attempt: () => Promise<Response>): Promise<T> {
  const first = await attempt();
  if (first.status !== 401) return unwrap<T>(first);
  await authenticate();
  return unwrap<T>(await attempt());
}

type Params = Record<string, string | number | boolean | null | undefined>;

export function apiGet<T>(path: string, params: Params = {}): Promise<T> {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== "") query.set(name, String(value));
  }
  const suffix = query.size ? `?${query}` : "";
  return withLogin<T>(() => send(`${path}${suffix}`, { method: "GET" }));
}

export function apiWrite<T>(
  method: "POST" | "PUT" | "PATCH",
  path: string,
  body: unknown,
  options: WriteOptions = {},
): Promise<T> {
  const fixed = { ...options, key: options.key ?? newId() };
  return withLogin<T>(() => send(path, writeInit(method, body, fixed)));
}

/** File response (export). */
export async function apiBlob(path: string): Promise<{ blob: Blob; name: string }> {
  let res = await send(path, { method: "GET" });
  if (res.status === 401) {
    await authenticate();
    res = await send(path, { method: "GET" });
  }
  if (!res.ok) await unwrap(res);
  const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1];
  return { blob: await res.blob(), name: name ?? "gymlog-export" };
}

/** Domain errors carry a Ukrainian message from the backend; the rest do not. */
export function errorMessage(cause: unknown): string {
  if (!(cause instanceof BackendError)) return "Щось пішло не так. Спробуйте ще раз.";
  if (cause.status === 0) return "Немає з’єднання. Перевірте мережу та спробуйте ще раз.";
  if (cause.error.code === "validation.error") return "Перевірте заповнені поля.";
  if (cause.status >= 500) return "Сервер не відповів як слід. Спробуйте за хвилину.";
  return cause.error.message;
}
