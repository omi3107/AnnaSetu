import { createApiClient } from './client';
import { session } from './session';

export * from './client';
export * from './errors';
export * from './roles';
export { session } from './session';

/** The app's API client. Base URL from `VITE_API_BASE_URL` (see `.env.example`). */
export const api = createApiClient({
  baseUrl: import.meta.env.VITE_API_BASE_URL ?? '/v1',
  getToken: session.getToken,
  getActiveRole: session.getActiveRole,
});
