import { makeMe } from '../../test/fakeAuth';
import { fakeCognito } from '../../test/fakeAuth';
import { pickActiveRole } from './AuthContext';
import { createAuthStore } from './authStore';

beforeEach(() => localStorage.clear());

it('keeps tokens on the device and refreshes when the ID token is about to expire', async () => {
  const cognito = fakeCognito({
    refresh: vi.fn(async () => ({ idToken: 'id2', refreshToken: 'r', expiresAt: 10_000_000 })),
  });
  let now = 0;
  const store = createAuthStore(cognito, () => now);
  store.signedIn({ idToken: 'id1', refreshToken: 'r', expiresAt: 3_600_000 });
  expect(await store.getToken()).toBe('id1');
  // A reload reads the same tokens (30-day session, D91).
  expect(createAuthStore(cognito, () => now).isSignedIn()).toBe(true);
  now = 3_590_000;
  expect(await store.getToken()).toBe('id2');
});

it('a failed refresh signs out', async () => {
  const cognito = fakeCognito({ refresh: vi.fn(async () => Promise.reject(new Error('expired'))) });
  const store = createAuthStore(cognito, () => 10);
  store.signedIn({ idToken: 'id', refreshToken: 'r', expiresAt: 0 });
  expect(await store.getToken()).toBeNull();
  expect(store.isSignedIn()).toBe(false);
});

it('sign-out clears tokens and revokes the refresh token (criterion 13)', async () => {
  const cognito = fakeCognito();
  const store = createAuthStore(cognito);
  store.signedIn({ idToken: 'id', refreshToken: 'r9', expiresAt: Date.now() + 1e7 });
  await store.signOut();
  expect(store.isSignedIn()).toBe(false);
  expect(localStorage.getItem('annasetu.tokens')).toBeNull();
  expect(cognito.revoke).toHaveBeenCalledWith('r9');
});

describe('pickActiveRole (criterion 12)', () => {
  const me = makeMe({
    lastActiveRole: 'ORG_ADMIN:o1',
    roles: [
      { role: 'ORG_ADMIN', scopeId: 'o1', status: 'ACTIVE', onboardedAt: 'x' },
      { role: 'SITE_INCHARGE', scopeId: 's1', status: 'ACTIVE', onboardedAt: 'x' },
      { role: 'VOLUNTEER', scopeId: 'o1', status: 'INVITED', onboardedAt: null },
    ],
  });

  it('opens in the role last used on this device', () => {
    expect(pickActiveRole(me, { role: 'SITE_INCHARGE', scopeId: 's1' })).toEqual({ role: 'SITE_INCHARGE', scopeId: 's1' });
  });
  it('falls back to the account, then the first active role; never an invited one', () => {
    expect(pickActiveRole(me, { role: 'VOLUNTEER', scopeId: 'o1' })).toEqual({ role: 'ORG_ADMIN', scopeId: 'o1' });
    expect(pickActiveRole({ ...me, lastActiveRole: null }, null)).toEqual({ role: 'ORG_ADMIN', scopeId: 'o1' });
    expect(pickActiveRole(makeMe({ roles: [] }), null)).toBeNull();
  });
  it('remembers the role on the device', () => {
    const store = createAuthStore(fakeCognito());
    store.rememberRole({ role: 'SITE_INCHARGE', scopeId: 's1' });
    expect(store.lastActiveRole()).toEqual({ role: 'SITE_INCHARGE', scopeId: 's1' });
  });
});
