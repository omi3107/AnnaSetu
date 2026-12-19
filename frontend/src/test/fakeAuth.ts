import { vi } from 'vitest';
import type { AuthValue, Me } from '../features/accounts-roles';
import type { CognitoAuth } from '../features/accounts-roles/cognito';

export function makeMe(overrides: Partial<Me> = {}): Me {
  return {
    userId: 'u1',
    email: 'rajesh@example.in',
    name: 'Rajesh',
    phone: null,
    preferredLanguage: 'en',
    notificationPrefs: { email: true, push: true },
    lastActiveRole: null,
    roles: [{ role: 'DONOR', scopeId: 'd1', status: 'ACTIVE', onboardedAt: '2026-12-18T10:00:00Z' }],
    version: 1,
    ...overrides,
  };
}

export function fakeCognito(overrides: Partial<CognitoAuth> = {}): CognitoAuth {
  return {
    start: vi.fn(async (email: string) => ({ email, kind: 'signIn' as const, session: 's1' })),
    verify: vi.fn(async () => ({ idToken: 'id', refreshToken: 'r', expiresAt: Date.now() + 3_600_000 })),
    resend: vi.fn(async (p) => p),
    refresh: vi.fn(),
    revoke: vi.fn(async () => undefined),
    ...overrides,
  } as CognitoAuth;
}

/** A signed-in AuthValue for screen tests. */
export function fakeAuth(overrides: Partial<AuthValue> = {}): AuthValue {
  const me = overrides.me === undefined ? makeMe() : overrides.me;
  return {
    status: 'signedIn',
    me,
    activeRole: { role: 'DONOR', scopeId: 'd1' },
    cognito: fakeCognito(),
    completeSignIn: vi.fn(async () => me),
    reloadMe: vi.fn(async () => me),
    updateMe: vi.fn(async (patch) => ({ ...(me as Me), ...patch }) as Me),
    setNotificationPrefs: vi.fn(async (notificationPrefs) => ({ ...(me as Me), notificationPrefs }) as Me),
    switchRole: vi.fn(),
    signOut: vi.fn(async () => undefined),
    ...overrides,
  };
}
