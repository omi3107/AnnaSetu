import { useTranslation } from 'react-i18next';
import { Link, Outlet } from 'react-router';
import { Icon } from '../../design';
import { RoleSwitcher, SuspendedBanner, useAuth } from '../../features/accounts-roles';
import { NotificationBell, NotificationToast } from '../../features/notifications';
import { LanguageSwitch } from '../../i18n/LanguageSwitch';
import { LIST_FOOD } from '../navigation';
import { Brand } from './Brand';
import { NavLinks } from './NavLinks';

/** Wide-screen layout, Untitled UI patterns: sidebar navigation + page header. */
export function DesktopShell() {
  const { t } = useTranslation();
  const { me, activeRole } = useAuth();
  return (
    <div className="shell shell--desktop" data-shell="desktop">
      <aside className="sidebar">
        <Brand />
        {activeRole?.role === 'DONOR' && (
          <Link to={LIST_FOOD.path} className="fab fab--inline">
            <Icon name={LIST_FOOD.icon} />
            {t(LIST_FOOD.labelKey)}
          </Link>
        )}
        <NavLinks className="sidebar__nav" />
      </aside>
      <div className="shell__main">
        <header className="page-header">
          <span className="tagline">{t('app.tagline')}</span>
          <RoleSwitcher />
          {me && <NotificationBell />}
          <LanguageSwitch />
        </header>
        <main className="shell__content">
          <SuspendedBanner />
          <Outlet />
          <NotificationToast />
        </main>
      </div>
    </div>
  );
}
