import { session } from '../api/session';
import { createRealtimeClient } from './client';

export * from './client';
export * from './useLiveResource';

/** The app's live-updates socket. URL from `VITE_WS_URL`; unset = polling only. */
export const realtime = createRealtimeClient({
  url: import.meta.env.VITE_WS_URL,
  getToken: session.getToken,
  getActiveRole: session.getActiveRole,
});
