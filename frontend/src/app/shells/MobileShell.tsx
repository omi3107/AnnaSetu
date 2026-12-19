import { useTranslation } from 'react-i18next';
import { Outlet } from 'react-router';
import { RoleSwitcher, SuspendedBanner } from '../../features/accounts-roles';
import { NotificationBell, NotificationToast } from '../../features/notifications';
import { LanguageSwitch } from '../../i18n/LanguageSwitch';
import { NavLinks } from './NavLinks';

/** Phone layout, Material 3 patterns: top app bar + bottom navigation bar. */
export function MobileShell() {
  const { t } = useTranslation();
  return (
    <div className="shell shell--mobile" data-shell="mobile">
      <header className="top-app-bar">
        <span className="brand">{t('app.name')}</span>
        <RoleSwitcher />
        <NotificationBell />
        <LanguageSwitch />
      </header>
      <main className="shell__content">
        <SuspendedBanner />
        <Outlet />
        <NotificationToast />
      </main>
      <NavLinks className="navigation-bar" />
    </div>
  );
}
