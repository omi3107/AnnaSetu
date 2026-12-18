import type { ActiveRole } from './roles';

/**
 * Where the API client gets the sign-in token and active role.
 * Placeholder until the accounts-roles tickets wire Cognito and the Role switcher.
 */
let tokenProvider: () => Promise<string | null> = async () => null;
let activeRole: ActiveRole | null = null;

export const session = {
  getToken: () => tokenProvider(),
  setTokenProvider(provider: () => Promise<string | null>) {
    tokenProvider = provider;
  },
  getActiveRole: () => activeRole,
  setActiveRole(role: ActiveRole | null) {
    activeRole = role;
  },
};
