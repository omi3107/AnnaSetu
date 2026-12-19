import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { formatActiveRole } from '../../lib/api';
import { realtime, type RealtimeClient, type ServerEvent, useLiveResource } from '../../lib/realtime';
import { useAuth } from '../accounts-roles';
import { type AppNotification, type Inbox, NotificationsApiContext } from './notificationsApi';

export interface InboxValue {
  inbox: Inbox | undefined;
  error: unknown;
  isLive: boolean;
  /** When the shown list was fetched; set from cache while offline. */
  updatedAt: string | null;
  fromCache: boolean;
  toast: AppNotification | null;
  dismissToast(): void;
  refresh(): Promise<void>;
  markRead(id: string): Promise<void>;
  readAll(): Promise<void>;
}

export const InboxContext = createContext<InboxValue | null>(null);

export function useInbox(): InboxValue | null {
  return useContext(InboxContext);
}

const CACHE_PREFIX = 'annasetu.inbox.';
const INFO_TOAST_MS = 6_000;

function readCache(key: string): { inbox: Inbox; savedAt: string } | null {
  try {
    const raw = localStorage.getItem(CACHE_PREFIX + key);
    return raw ? (JSON.parse(raw) as { inbox: Inbox; savedAt: string }) : null;
  } catch {
    return null;
  }
}

function writeCache(key: string, inbox: Inbox, savedAt: string): void {
  try {
    localStorage.setItem(CACHE_PREFIX + key, JSON.stringify({ inbox, savedAt }));
  } catch {
    // Storage full or blocked: no offline copy.
  }
}

/** Short beep + vibration for action-needed alerts while the app is open (spec). */
export function alertUser(): void {
  try {
    navigator.vibrate?.([200, 100, 200]);
  } catch {
    // Not supported.
  }
  try {
    const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    osc.frequency.value = 880;
    osc.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.2);
    osc.onended = () => void ctx.close();
  } catch {
    // Autoplay blocked: vibration and the banner still show.
  }
}

/**
 * The signed-in user's inbox for the active role: live over WebSocket
 * (`notification.new` / `.closed`), polled every 5 s while the socket is down,
 * cached for offline (criterion 14).
 */
export function InboxProvider({ children, client = realtime }: { children: ReactNode; client?: RealtimeClient }) {
  const { activeRole } = useAuth();
  const notificationsApi = useContext(NotificationsApiContext);
  const roleKey = activeRole ? formatActiveRole(activeRole) : null;
  const [toast, setToast] = useState<AppNotification | null>(null);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const load = useCallback(
    async (signal: AbortSignal) => {
      const inbox = await notificationsApi.inbox(signal);
      const now = new Date().toISOString();
      if (roleKey) writeCache(roleKey, inbox, now);
      setUpdatedAt(now);
      return inbox;
    },
    [notificationsApi, roleKey],
  );

  const onEvent = useCallback(
    (event: ServerEvent) => {
      if (event.type !== 'notification.new' || !event.data) return;
      const n = event.data as unknown as AppNotification;
      const nRole = n.scopeId ? `${n.role}:${n.scopeId}` : n.role;
      if (roleKey && nRole !== roleKey) return;
      clearTimeout(timer.current);
      setToast(n);
      if (n.actionNeeded) alertUser();
      else timer.current = setTimeout(() => setToast(null), INFO_TOAST_MS);
    },
    [roleKey],
  );

  const live = useLiveResource<Inbox>(roleKey ? { inbox: true } : null, load, { client, onEvent });
  const { refresh } = live;

  // The subject stays the same across role switches: reload for the new role.
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (roleKey) void refresh();
  }, [roleKey, refresh]);
  useEffect(() => () => clearTimeout(timer.current), []);

  const cached = roleKey && live.error ? readCache(roleKey) : null;
  const value = useMemo<InboxValue>(
    () => ({
      inbox: live.error && cached ? cached.inbox : live.data,
      error: live.error,
      isLive: live.isLive,
      updatedAt: live.error && cached ? cached.savedAt : updatedAt,
      fromCache: Boolean(live.error && cached),
      toast,
      dismissToast: () => setToast(null),
      refresh,
      markRead: async (id) => {
        await notificationsApi.markRead(id);
        await refresh();
      },
      readAll: async () => {
        await notificationsApi.readAll();
        await refresh();
      },
    }),
    [live.data, live.error, live.isLive, cached, updatedAt, toast, refresh, notificationsApi],
  );
  return <InboxContext.Provider value={value}>{children}</InboxContext.Provider>;
}
