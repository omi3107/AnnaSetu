import { useTranslation } from 'react-i18next';
import { Navigate } from 'react-router';
import { useAuth } from '../features/accounts-roles';
import { DonorHome } from '../features/donor-home/DonorHome';
import { navFor } from './navigation';

/** Donors get their feed; other roles go straight to their own main screen. */
export function HomePage() {
  const { t } = useTranslation();
  const { activeRole } = useAuth();
  if (activeRole?.role === 'DONOR') return <DonorHome />;
  if (activeRole) return <Navigate to={navFor(activeRole.role)[0]!.path} replace />;
  return (
    <section>
      <h1>{t('home.title')}</h1>
      <p>{t('home.body')}</p>
    </section>
  );
}
