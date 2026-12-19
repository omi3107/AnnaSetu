import { type ActiveRole, formatActiveRole } from '../api/roles';

type MaybePromise<T> = T | Promise<T>;

/** What a screen watches live (docs/api.md §14). */
export type Subject = { listingId: string } | { jobId: string } | { inbox: true };

/** Server push: `{ type, at, data }` plus `listingId` / `jobId` for subscriptions. */
export interface ServerEvent {
  type: string;
  at?: string;
  data?: Record<string, unknown>;
  listingId?: string;
  jobId?: string;
}

/** `open` = live; anything else means screens should poll. */
export type RealtimeStatus = 'idle' | 'connecting' | 'open' | 'closed';

export interface RealtimeOptions {
  /** `wss://<ws-id>.execute-api.ap-south-1.amazonaws.com/v1`; unset = polling only. */
  url: string | undefined;
  getToken: () => MaybePromise<string | null>;
  getActiveRole: () => ActiveRole | null;
  WebSocketImpl?: typeof WebSocket;
  /** Wait before each reconnect attempt; the last value repeats. */
  reconnectDelaysMs?: number[];
  /** Keep-alive under API Gateway's 10-minute idle timeout. */
  pingIntervalMs?: number;
}

export const INBOX = 'INBOX';

export const subjectKey = (s: Subject): string =>
  'listingId' in s ? `LST#${s.listingId}` : 'jobId' in s ? `JOB#${s.jobId}` : INBOX;

/** `notification.*` is pushed to the user's every connection (no server subscription). */
const eventKey = (e: ServerEvent): string | null =>
  e.type.startsWith('notification.')
    ? INBOX
    : e.listingId
      ? `LST#${e.listingId}`
      : e.jobId
        ? `JOB#${e.jobId}`
        : null;

const serverSubscribe = (s: Subject): boolean => !('inbox' in s);

type Listener = (event: ServerEvent) => void;

/**
 * One shared socket for the app. Subscriptions are ref-counted per Listing/Job and
 * re-sent after every reconnect. Reconnects with backoff while anything is subscribed.
 */
export function createRealtimeClient(options: RealtimeOptions) {
  const WS = options.WebSocketImpl ?? globalThis.WebSocket;
  const delays = options.reconnectDelaysMs ?? [1_000, 2_000, 5_000, 10_000, 30_000];
  const pingMs = options.pingIntervalMs ?? 8 * 60_000;

  const subs = new Map<string, { subject: Subject; listeners: Set<Listener> }>();
  const statusListeners = new Set<(s: RealtimeStatus) => void>();
  let status: RealtimeStatus = 'idle';
  let socket: WebSocket | null = null;
  let attempt = 0;
  let reconnectTimer: ReturnType<typeof setTimeout> | undefined;
  let pingTimer: ReturnType<typeof setInterval> | undefined;
  let generation = 0; // ignores callbacks from sockets we already dropped

  const setStatus = (next: RealtimeStatus) => {
    if (next === status) return;
    status = next;
    statusListeners.forEach((l) => l(next));
  };

  const send = (body: object) => {
    if (socket?.readyState === WS.OPEN) socket.send(JSON.stringify(body));
  };

  const scheduleReconnect = () => {
    if (subs.size === 0 || reconnectTimer !== undefined) return;
    const wait = delays[Math.min(attempt, delays.length - 1)] ?? 30_000;
    attempt += 1;
    reconnectTimer = setTimeout(() => {
      reconnectTimer = undefined;
      void connect();
    }, wait);
  };

  const teardown = () => {
    generation += 1;
    clearInterval(pingTimer);
    pingTimer = undefined;
    const old = socket;
    socket = null;
    if (old && old.readyState !== WS.CLOSED && old.readyState !== WS.CLOSING) old.close();
  };

  async function connect() {
    if (socket || subs.size === 0) return;
    if (!options.url) {
      setStatus('closed'); // not configured: screens poll
      return;
    }
    setStatus('connecting');
    const gen = ++generation;
    const [token, role] = [await options.getToken(), options.getActiveRole()];
    if (gen !== generation) return;
    if (!token || !role) {
      setStatus('closed');
      scheduleReconnect();
      return;
    }
    const url = new URL(options.url);
    url.searchParams.set('token', token);
    url.searchParams.set('role', formatActiveRole(role));
    const ws = new WS(url.toString());
    socket = ws;

    ws.onopen = () => {
      if (gen !== generation) return;
      attempt = 0;
      setStatus('open');
      subs.forEach(({ subject }) => {
        if (serverSubscribe(subject)) send({ action: 'subscribe', ...subject });
      });
      pingTimer = setInterval(() => send({ action: 'ping' }), pingMs);
    };
    ws.onmessage = (msg: MessageEvent) => {
      if (gen !== generation) return;
      let event: ServerEvent;
      try {
        event = JSON.parse(String(msg.data)) as ServerEvent;
      } catch {
        return;
      }
      const key = eventKey(event);
      if (key) subs.get(key)?.listeners.forEach((l) => l(event));
    };
    ws.onclose = () => {
      if (gen !== generation) return;
      teardown();
      setStatus('closed');
      scheduleReconnect();
    };
  }

  return {
    /** Live events for a Listing/Job, or the user's inbox. Returns the unsubscribe function. */
    subscribe(subject: Subject, listener: Listener): () => void {
      const key = subjectKey(subject);
      let entry = subs.get(key);
      if (!entry) {
        entry = { subject, listeners: new Set() };
        subs.set(key, entry);
        if (serverSubscribe(subject)) send({ action: 'subscribe', ...subject });
      }
      entry.listeners.add(listener);
      void connect();
      return () => {
        const current = subs.get(key);
        if (!current) return;
        current.listeners.delete(listener);
        if (current.listeners.size > 0) return;
        subs.delete(key);
        if (serverSubscribe(subject)) send({ action: 'unsubscribe', ...subject });
        if (subs.size === 0) {
          clearTimeout(reconnectTimer);
          reconnectTimer = undefined;
          teardown();
          setStatus('idle');
        }
      };
    },
    onStatus(listener: (s: RealtimeStatus) => void): () => void {
      statusListeners.add(listener);
      return () => statusListeners.delete(listener);
    },
    getStatus: () => status,
  };
}

export type RealtimeClient = ReturnType<typeof createRealtimeClient>;
