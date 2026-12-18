import { useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { AuthContext } from './AuthContext';

/** "Suspended role" banner with the Reason (spec; criterion 10). */
export function SuspendedBanner() {
  const { t } = useTranslation();
  const auth = useContext(AuthContext);
  const active = auth?.activeRole;
  const role = active
    ? auth?.me?.roles.find((r) => r.role === active.role && (r.scopeId ?? undefined) === active.scopeId)
    : undefined;
  if (!role?.suspended && role?.status !== 'SUSPENDED') return null;
  return (
    <p role="alert" className="suspended-banner">
      {t('admin.suspendedBanner')}
      {role.statusReason && ` ${t('admin.reasonLabel')}: ${role.statusReason}`}
    </p>
  );
}
