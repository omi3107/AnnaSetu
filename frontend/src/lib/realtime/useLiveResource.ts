import { useCallback, useEffect, useRef, useState } from 'react';
import { type RealtimeClient, type ServerEvent, type Subject, subjectKey } from './client';

export const POLL_INTERVAL_MS = 5_000; // D64

export interface LiveResourceOptions {
  client: RealtimeClient;
  pollIntervalMs?: number;
  /** Called for every pushed event, before the refetch. */
  onEvent?: (event: ServerEvent) => void;
}

export interface LiveResource<T> {
  data: T | undefined;
  error: unknown;
  /** True while the socket is open; false while polling. */
  isLive: boolean;
  refresh: () => Promise<void>;
}

/**
 * Keep a REST resource fresh: refetch on each pushed event while the socket is
 * open; poll every 5 s while it is not; refetch once when it comes back (events
 * may have been missed). `load` reads the REST resource (e.g. `GET /listings/{id}`).
 */
export function useLiveResource<T>(
  subject: Subject | null,
  load: (signal: AbortSignal) => Promise<T>,
  { client, pollIntervalMs = POLL_INTERVAL_MS, onEvent }: LiveResourceOptions,
): LiveResource<T> {
  const [data, setData] = useState<T | undefined>(undefined);
  const [error, setError] = useState<unknown>(undefined);
  const [isLive, setIsLive] = useState(client.getStatus() === 'open');

  const loadRef = useRef(load);
  const onEventRef = useRef(onEvent);
  loadRef.current = load;
  onEventRef.current = onEvent;
  const inFlight = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    inFlight.current?.abort(); // latest request wins
    const controller = new AbortController();
    inFlight.current = controller;
    try {
      const result = await loadRef.current(controller.signal);
      if (!controller.signal.aborted) {
        setData(result);
        setError(undefined);
      }
    } catch (e) {
      if (!controller.signal.aborted) setError(e);
    }
  }, []);

  const key = subject ? subjectKey(subject) : null;

  useEffect(() => {
    if (!subject) return;
    let poll: ReturnType<typeof setInterval> | undefined;
    const startPolling = () => {
      if (poll === undefined) poll = setInterval(() => void refresh(), pollIntervalMs);
    };
    const stopPolling = () => {
      clearInterval(poll);
      poll = undefined;
    };

    void refresh();
    const unsubscribe = client.subscribe(subject, (event) => {
      onEventRef.current?.(event);
      void refresh();
    });
    const apply = (status: string, catchUp: boolean) => {
      const live = status === 'open';
      setIsLive(live);
      if (live) {
        stopPolling();
        if (catchUp) void refresh();
      } else {
        startPolling();
      }
    };
    apply(client.getStatus(), false);
    const offStatus = client.onStatus((s) => apply(s, true));

    return () => {
      offStatus();
      unsubscribe();
      stopPolling();
      inFlight.current?.abort();
    };
    // `subject` is identified by `key`; a new object for the same item must not resubscribe.
  }, [key, client, pollIntervalMs, refresh]);

  return { data, error, isLive, refresh };
}
