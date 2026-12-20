import { useTranslation } from 'react-i18next';
import { NavLink } from 'react-router';
import { Icon } from '../../design';
import { useAuth } from '../../features/accounts-roles';
import { useInbox } from '../../features/notifications';
import { navFor } from '../navigation';

/** Role-aware destinations; nothing when signed out. */
export function NavLinks({ className }: { className: string }) {
  const { t } = useTranslation();
  const { me, activeRole } = useAuth();
  const unread = useInbox()?.inbox?.unread ?? 0;
  if (!me) return null;
  return (
    <nav className={className} aria-label={t('nav.label')}>
      {navFor(activeRole?.role).map((item) => (
        <NavLink key={item.path} to={item.path} end={item.path === '/' || item.path === '/impact'} className="nav-link">
          <span className="nav-link__icon">
            <Icon name={item.icon} />
            {item.path === '/notifications' && unread > 0 && <span className="nav-link__dot" aria-hidden="true" />}
          </span>
          <span className="nav-link__label">{t(item.labelKey)}</span>
        </NavLink>
      ))}
    </nav>
  );
}
