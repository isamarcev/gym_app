"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage } from "@/lib/api";

export interface Loaded<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
  set: (data: T) => void;
}

/** Fetch on mount and whenever `key` changes; a late old answer is dropped. */
export function useLoad<T>(key: string, fetcher: () => Promise<T>): Loaded<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const turn = useRef(0);
  const latest = useRef(fetcher);
  latest.current = fetcher;

  const reload = useCallback(() => {
    const mine = ++turn.current;
    setLoading(true);
    setError(null);
    latest.current().then(
      (value) => {
        if (mine !== turn.current) return;
        setData(value);
        setLoading(false);
      },
      (cause: unknown) => {
        if (mine !== turn.current) return;
        setError(errorMessage(cause));
        setLoading(false);
      },
    );
  }, []);

  useEffect(() => {
    reload();
    return () => {
      turn.current++;
    };
  }, [key, reload]);

  return { data, error, loading, reload, set: setData };
}
