import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { APP_CONFIG } from '../../config/constants';
import { changeLanguage, isLanguage } from '../../i18n';
import { session, type ActiveRole, type Role } from '../../lib/api';
import { createRealtimeClient, type RealtimeClient } from '../../lib/realtime';
import { services, type ServiceRegistry } from '../../services';
import type { User } from '../../types';

const STORAGE_USER_KEY = 'annasetu.session.user';
const STORAGE_ROLE_KEY = 'annasetu.session.activeRole';
const STORAGE_TOKEN_KEY = 'annasetu.session.token';

interface AuthContextValue {
  user: User | null;
  activeRole: ActiveRole | null;
  isAuthenticated: boolean;
  loading: boolean;
  setSignedInSession: (user: User, token: string) => void;
  refreshUser: () => Promise<void>;
  switchRole: (role: ActiveRole) => void;
  signOut: () => Promise<void>;
}

const ServicesContext = createContext<ServiceRegistry>(services);
const AuthContext = createContext<AuthContextValue | null>(null);
const RealtimeContext = createContext<RealtimeClient | null>(null);

function parseRoleString(raw?: string | null): ActiveRole | null {
  if (!raw) return null;
  const [role, scopeId] = raw.split(':') as [Role, string | undefined];
  return role ? { role, scopeId: scopeId || undefined } : null;
}

export function AppProviders({
  children,
  registry = services,
}: {
  children: ReactNode;
  registry?: ServiceRegistry;
}) {
  const [user, setUser] = useState<User | null>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_USER_KEY);
      return saved ? (JSON.parse(saved) as User) : null;
    } catch {
      return null;
    }
  });

  const [activeRole, setActiveRole] = useState<ActiveRole | null>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_ROLE_KEY);
      return saved ? (JSON.parse(saved) as ActiveRole) : null;
    } catch {
      return null;
    }
  });

  const [loading, setLoading] = useState(false);

  useEffect(() => {
    try {
      const token = localStorage.getItem(STORAGE_TOKEN_KEY);
      if (token) session.setTokenProvider(async () => token);
    } catch {
      // Ignore storage access errors in private browsing.
    }
    session.setActiveRole(activeRole);
  }, [activeRole]);

  const realtimeClient = useMemo(
    () =>
      createRealtimeClient({
        url: APP_CONFIG.wsUrl || undefined,
        getToken: () => session.getToken(),
        getActiveRole: () => session.getActiveRole(),
      }),
    [],
  );

  const setSignedInSession = useCallback((nextUser: User, token: string) => {
    setUser(nextUser);
    const preferred =
      parseRoleString(nextUser.lastActiveRole) ??
      (nextUser.memberships[0]
        ? { role: nextUser.memberships[0].role, scopeId: nextUser.memberships[0].scopeId }
        : null);
    setActiveRole(preferred);
    session.setTokenProvider(async () => token);
    session.setActiveRole(preferred);
    if (isLanguage(nextUser.preferredLanguage)) {
      void changeLanguage(nextUser.preferredLanguage);
    }
    try {
      localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(nextUser));
      localStorage.setItem(STORAGE_TOKEN_KEY, token);
      if (preferred) localStorage.setItem(STORAGE_ROLE_KEY, JSON.stringify(preferred));
    } catch {
      // Ignore storage errors.
    }
  }, []);

  const switchRole = useCallback((nextRole: ActiveRole) => {
    setActiveRole(nextRole);
    session.setActiveRole(nextRole);
    try {
      localStorage.setItem(STORAGE_ROLE_KEY, JSON.stringify(nextRole));
    } catch {
      // Ignore storage errors.
    }
  }, []);

  const refreshUser = useCallback(async () => {
    setLoading(true);
    try {
      const next = await registry.auth.getMe();
      setUser(next);
      localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(next));
    } finally {
      setLoading(false);
    }
  }, [registry]);

  const signOut = useCallback(async () => {
    await registry.auth.signOut();
    setUser(null);
    setActiveRole(null);
    session.setTokenProvider(async () => null);
    session.setActiveRole(null);
    try {
      localStorage.removeItem(STORAGE_USER_KEY);
      localStorage.removeItem(STORAGE_ROLE_KEY);
      localStorage.removeItem(STORAGE_TOKEN_KEY);
    } catch {
      // Ignore storage errors.
    }
  }, [registry]);

  const authValue = useMemo<AuthContextValue>(
    () => ({
      user,
      activeRole,
      isAuthenticated: Boolean(user),
      loading,
      setSignedInSession,
      refreshUser,
      switchRole,
      signOut,
    }),
    [user, activeRole, loading, setSignedInSession, refreshUser, switchRole, signOut],
  );

  return (
    <ServicesContext.Provider value={registry}>
      <AuthContext.Provider value={authValue}>
        <RealtimeContext.Provider value={realtimeClient}>{children}</RealtimeContext.Provider>
      </AuthContext.Provider>
    </ServicesContext.Provider>
  );
}

export function useServices(): ServiceRegistry {
  return useContext(ServicesContext);
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AppProviders');
  return ctx;
}

export function useRealtime(): RealtimeClient {
  const ctx = useContext(RealtimeContext);
  if (!ctx) throw new Error('useRealtime must be used inside AppProviders');
  return ctx;
}
