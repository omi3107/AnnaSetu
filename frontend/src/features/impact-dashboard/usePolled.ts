import { useCallback, useEffect, useRef, useState } from 'react';

export interface Polled<T> {
  data: T | undefined;
  error: unknown;
  loading: boolean;
  refresh: () => Promise<void>;
}

/** Loads now and every `everyMs` (public numbers refresh within a minute, criterion 7).
 * Keeps the last good data when a reload fails (spec: "last cached numbers if any"). */
export function usePolled<T>(load: () => Promise<T>, everyMs = 60_000): Polled<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<unknown>();
  const [loading, setLoading] = useState(true);
  const seq = useRef(0);

  const refresh = useCallback(async () => {
    const mine = ++seq.current;
    setLoading(true);
    try {
      const out = await load();
      if (mine !== seq.current) return;
      setData(out);
      setError(undefined);
    } catch (e) {
      if (mine === seq.current) setError(e);
    } finally {
      if (mine === seq.current) setLoading(false);
    }
  }, [load]);

  useEffect(() => {
    setData(undefined);
    void refresh();
    if (!everyMs) return;
    const id = setInterval(() => void refresh(), everyMs);
    return () => clearInterval(id);
  }, [refresh, everyMs]);

  return { data, error, loading, refresh };
}
