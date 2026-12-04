"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "./api";

export interface Resource<T> {
  data: T | undefined;
  error: ApiError | Error | undefined;
  loading: boolean;
  reload: () => Promise<void>;
  setData: (v: T | undefined) => void;
}

/**
 * Load data with a fetcher that takes an AbortSignal. Reloads when `key` changes; ignores stale responses.
 * `key = null` pauses loading (e.g. waiting for an id).
 */
export function useResource<T>(fetcher: (signal: AbortSignal) => Promise<T>, key: string | null): Resource<T> {
  const [data, setData] = useState<T | undefined>(undefined);
  const [error, setError] = useState<ApiError | Error | undefined>(undefined);
  const [loading, setLoading] = useState(key !== null);
  const fetcherRef = useRef(fetcher);
  const runId = useRef(0);

  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  const run = useCallback(async () => {
    const id = ++runId.current;
    const ctrl = new AbortController();
    setLoading(true);
    setError(undefined);
    try {
      const res = await fetcherRef.current(ctrl.signal);
      if (id === runId.current) setData(res);
    } catch (e) {
      if (id === runId.current && !(e instanceof DOMException && e.name === "AbortError")) setError(e as Error);
    } finally {
      if (id === runId.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (key === null) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- data loading effect
    void run();
    return () => {
      // Intentionally the *current* counter: bumping it makes any in-flight response stale.
      // eslint-disable-next-line react-hooks/exhaustive-deps
      runId.current++;
    };
  }, [key, run]);

  return { data, error, loading, reload: run, setData };
}
