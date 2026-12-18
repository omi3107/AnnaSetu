import type { ActiveRole, Role } from '../../lib/api/roles';
import { ROLES } from '../../lib/api/roles';
import type { CognitoAuth, Tokens } from './cognito';

const TOKENS_KEY = 'annasetu.tokens';
const ROLE_KEY = 'annasetu.lastActiveRole';
/** Refresh a little before the ID token expires. */
const EARLY_MS = 60_000;

function read<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function write(key: string, value: unknown): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage blocked: the session lasts only while the tab is open.
  }
}

export function parseActiveRole(raw: unknown): ActiveRole | null {
  if (typeof raw !== 'string') return null;
  const [role, scopeId] = raw.split(':');
  if (!(ROLES as readonly string[]).includes(role ?? '')) return null;
  return scopeId ? { role: role as Role, scopeId } : { role: role as Role };
}

/**
 * Tokens on the device (30-day refresh token, D91) and the last used role.
 * `getToken` refreshes the ID token when it is about to expire.
 */
export function createAuthStore(cognito: CognitoAuth, now: () => number = Date.now) {
  let tokens = read<Tokens>(TOKENS_KEY);
  let refreshing: Promise<string | null> | null = null;
  const listeners = new Set<() => void>();
  const notify = () => listeners.forEach((l) => l());

  function save(next: Tokens | null) {
    tokens = next;
    write(TOKENS_KEY, next);
    notify();
  }

  return {
    isSignedIn: () => tokens !== null,
    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    signedIn(next: Tokens) {
      save(next);
    },
    async getToken(): Promise<string | null> {
      if (!tokens) return null;
      if (tokens.expiresAt - EARLY_MS > now()) return tokens.idToken;
      refreshing ??= cognito
        .refresh(tokens.refreshToken)
        .then((t) => {
          save(t);
          return t.idToken;
        })
        .catch(() => {
          save(null); // refresh token expired or revoked: sign in again
          return null;
        })
        .finally(() => {
          refreshing = null;
        });
      return refreshing;
    },
    /** Clears tokens on this device and revokes the refresh token (criterion 13). */
    async signOut() {
      const old = tokens;
      save(null);
      if (old?.refreshToken) await cognito.revoke(old.refreshToken).catch(() => undefined);
    },
    lastActiveRole: () => parseActiveRole(read<string>(ROLE_KEY)),
    rememberRole(role: ActiveRole | null) {
      write(ROLE_KEY, role ? (role.scopeId ? `${role.role}:${role.scopeId}` : role.role) : null);
      notify();
    },
  };
}

export type AuthStore = ReturnType<typeof createAuthStore>;
