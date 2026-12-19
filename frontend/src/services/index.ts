import { APP_CONFIG } from '../config/constants';
import { createApiClient, session } from '../lib/api';
import { createMockServices } from './adapters/mockServices';
import { createApiServices } from './api/apiServices';
import type { ServiceRegistry } from './api/contracts';

const apiClient = createApiClient({
  baseUrl: APP_CONFIG.apiBaseUrl || 'http://localhost:3000/v1',
  getToken: () => session.getToken(),
  getActiveRole: () => session.getActiveRole(),
});

/**
 * Active service registry selected by `VITE_USE_MOCK_API`.
 * Components import `services` or individual services via `useServices()`, never raw `fetch`.
 */
export const services: ServiceRegistry = APP_CONFIG.useMockApi
  ? createMockServices()
  : createApiServices(apiClient);

export type { ServiceRegistry };
export * from './api/contracts';
export { ENDPOINTS } from './api/endpoints';
