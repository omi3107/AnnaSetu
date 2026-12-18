import { useTranslation } from 'react-i18next';
import { Navigate, Outlet, useLocation } from 'react-router';
import { useAuth } from './AuthContext';

/** Signed-in screens. Public ones (impact dashboard, D50) sit outside this. */
export function RequireAuth() {
  const { status, reloadMe } = useAuth();
  const { t } = useTranslation();
  const location = useLocation();
  if (status === 'signedOut') return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />;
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
  return <Outlet />;
}
