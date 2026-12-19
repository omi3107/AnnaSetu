import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { changeLanguage } from '../../i18n';
import { type ApiClient, type ActiveRole, formatActiveRole, session } from '../../lib/api';
import { forgetPushDevice } from '../../lib/push';
import type { AuthStore } from './authStore';
import { parseActiveRole } from './authStore';
import type { CognitoAuth, Tokens } from './cognito';
import type { Me, MePatch } from './types';

export type AuthStatus = 'signedOut' | 'loading' | 'signedIn' | 'error';

export interface AuthValue {
  status: AuthStatus;
  me: Me | null;
  activeRole: ActiveRole | null;
  cognito: CognitoAuth;
  completeSignIn(tokens: Tokens): Promise<Me | null>;
  reloadMe(): Promise<Me | null>;
  updateMe(patch: MePatch): Promise<Me>;
  setNotificationPrefs(prefs: Me['notificationPrefs']): Promise<Me>;
  switchRole(role: ActiveRole): void;
  signOut(): Promise<void>;
}

export const AuthContext = createContext<AuthValue | null>(null);

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth needs <AuthProvider>');
  return value;
}

const sameRole = (a: ActiveRole, b: { role: string; scopeId: string | null }) =>
  a.role === b.role && (a.scopeId ?? null) === (b.scopeId ?? null);

/** Last used role on this device, then on the account, else the first ACTIVE one (D91). */
export function pickActiveRole(me: Me, deviceRole: ActiveRole | null): ActiveRole | null {
  const usable = me.roles.filter((r) => r.status === 'ACTIVE' || r.status === 'SUSPENDED');
  for (const wanted of [deviceRole, parseActiveRole(me.lastActiveRole)]) {
    if (wanted && usable.some((r) => sameRole(wanted, r))) return wanted;
  }
  const first = usable[0];
  return first ? (first.scopeId ? { role: first.role, scopeId: first.scopeId } : { role: first.role }) : null;
}

interface ProviderProps {
  cognito: CognitoAuth;
  store: AuthStore;
  api: ApiClient;
  children: ReactNode;
}

export function AuthProvider({ cognito, store, api, children }: ProviderProps) {
  const [status, setStatus] = useState<AuthStatus>(store.isSignedIn() ? 'loading' : 'signedOut');
  const [me, setMe] = useState<Me | null>(null);
  const [activeRole, setActiveRole] = useState<ActiveRole | null>(null);

  useEffect(() => {
    session.setTokenProvider(() => store.getToken());
  }, [store]);

  const applyRole = useCallback(
    (role: ActiveRole | null) => {
      session.setActiveRole(role);
      store.rememberRole(role);
      setActiveRole(role);
    },
    [store],
  );

  const reloadMe = useCallback(async () => {
    if (!store.isSignedIn()) {
      setStatus('signedOut');
      return null;
    }
    try {
      const loaded = await api.get<Me>('/me');
      setMe(loaded);
      applyRole(pickActiveRole(loaded, store.lastActiveRole()));
      void changeLanguage(loaded.preferredLanguage);
      setStatus('signedIn');
      return loaded;
    } catch {
      setStatus(store.isSignedIn() ? 'error' : 'signedOut');
      return null;
    }
  }, [api, store, applyRole]);

  useEffect(() => {
    if (store.isSignedIn()) void reloadMe();
  }, [store, reloadMe]);

  const value = useMemo<AuthValue>(
    () => ({
      status,
      me,
      activeRole,
      cognito,
      async completeSignIn(tokens) {
        store.signedIn(tokens);
        setStatus('loading');
        return reloadMe();
      },
      reloadMe,
      async updateMe(patch) {
        const updated = await api.patch<Me>('/me', patch);
        setMe(updated);
        if (patch.preferredLanguage) await changeLanguage(updated.preferredLanguage);
        return updated;
      },
      async setNotificationPrefs(prefs) {
        const updated = await api.put<Me>('/me/notification-prefs', prefs);
        setMe(updated);
        return updated;
      },
      switchRole(role) {
        applyRole(role);
        void api.patch('/me', { lastActiveRole: formatActiveRole(role) }).catch(() => undefined);
      },
      async signOut() {
        // While still signed in: stop pushes to this device (notifications criterion 9).
        await forgetPushDevice(api).catch(() => undefined);
        await store.signOut();
        session.setActiveRole(null);
        setMe(null);
        setActiveRole(null);
        setStatus('signedOut');
      },
    }),
    [status, me, activeRole, cognito, store, api, reloadMe, applyRole],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
