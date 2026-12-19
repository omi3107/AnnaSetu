import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';

/** One in-app notification (api.md §10; text is rendered here from `type` + `params`). */
export interface AppNotification {
  notificationId: string;
  type: string;
  at: string;
  role: string;
  scopeId?: string;
  listingId?: string;
  entityId?: string;
  params?: Record<string, string | number | boolean>;
  actionNeeded: boolean;
  /** Screen + role to open, e.g. `/offers?role=SITE_INCHARGE:<siteId>` (D76). */
  deepLink: string;
  readAt?: string;
  closedAt?: string;
  /** Active role of whoever acted, e.g. `SITE_INCHARGE:<siteId>` (D34). */
  closedByRole?: string;
}

export interface Inbox {
  items: AppNotification[];
  unread: number;
}

export interface NotificationsApi {
  inbox(signal?: AbortSignal): Promise<Inbox>;
  markRead(notificationId: string): Promise<void>;
  readAll(): Promise<void>;
}

const enc = encodeURIComponent;

export function createNotificationsApi(client: ApiClient = api): NotificationsApi {
  return {
    inbox: (signal) => client.get<Inbox>('/notifications', { signal }),
    markRead: async (id) => {
      await client.post(`/notifications/${enc(id)}/read`);
    },
    readAll: async () => {
      await client.post('/notifications/read-all');
    },
  };
}

export const NotificationsApiContext = createContext<NotificationsApi>(createNotificationsApi());

/** Open action-needed alerts first, then everything else newest first. */
export function sortInbox(items: AppNotification[]): { needsAction: AppNotification[]; rest: AppNotification[] } {
  const byTime = [...items].sort((a, b) => b.at.localeCompare(a.at));
  return {
    needsAction: byTime.filter((n) => n.actionNeeded && !n.closedAt),
    rest: byTime.filter((n) => !(n.actionNeeded && !n.closedAt)),
  };
}
