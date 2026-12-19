import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, Navigate, Outlet, useLocation, useNavigate, useSearchParams } from 'react-router';
import { formatActiveRole } from '../../lib/api';
import { useAuth } from './AuthContext';
import { parseActiveRole } from './authStore';

/** Signed-in screens. Public ones (impact dashboard, D50) sit outside this. */
export function RequireAuth() {
  const { status, reloadMe } = useAuth();
  const { t } = useTranslation();
  const location = useLocation();
  if (status === 'signedOut')
    return <Navigate to="/sign-in" replace state={{ from: location.pathname + location.search }} />;
  if (status === 'loading') return <p role="status">{t('auth.loading')}</p>;
  if (status === 'error')
    return (
      <p role="alert">
        {t('auth.loadFailed')}{' '}
        <button type="button" onClick={() => void reloadMe()}>
          {t('foodSafety.retry')}
        </button>
      </p>
    );
  return <DeepLinkRole />;
}

/**
 * Notification deep links carry `?role=<ROLE>:<scopeId>` (D76, D90). A held role is
 * switched to before the screen opens; a role not held shows a safe message instead.
 */
function DeepLinkRole() {
  const { me, activeRole, switchRole } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const [params] = useSearchParams();
  const raw = params.get('role');
  const wanted = raw === null ? null : parseActiveRole(raw);
  const held =
    wanted !== null &&
    (me?.roles ?? []).some(
      (r) =>
        (r.status === 'ACTIVE' || r.status === 'SUSPENDED') &&
        formatActiveRole({ role: r.role, scopeId: r.scopeId ?? undefined }) === formatActiveRole(wanted),
    );

  useEffect(() => {
    if (!held || !wanted) return;
    if (!activeRole || formatActiveRole(activeRole) !== formatActiveRole(wanted)) switchRole(wanted);
    const rest = new URLSearchParams(params);
    rest.delete('role');
    const search = rest.toString();
    void navigate({ pathname: location.pathname, search: search ? `?${search}` : '' }, { replace: true });
    // Runs once per deep link; `wanted` is derived from `raw`.
  }, [raw, held]);

  if (raw === null) return <Outlet />;
  if (!held)
    return (
      <section role="alert" className="auth-card">
        <p>{t('auth.deepLink.notHeld')}</p>
        <Link to="/">{t('auth.deepLink.home')}</Link>
      </section>
    );
  return <p role="status">{t('auth.loading')}</p>;
}
