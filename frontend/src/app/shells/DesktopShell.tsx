import { useTranslation } from 'react-i18next';
import { Outlet } from 'react-router';
import { RoleSwitcher, SuspendedBanner } from '../../features/accounts-roles';
import { NotificationBell, NotificationToast } from '../../features/notifications';
import { LanguageSwitch } from '../../i18n/LanguageSwitch';
import { NavLinks } from './NavLinks';

/** Wide-screen layout, Untitled UI patterns: sidebar navigation + page header. */
export function DesktopShell() {
  const { t } = useTranslation();
  return (
    <div className="shell shell--desktop" data-shell="desktop">
      <aside className="sidebar">
        <span className="brand">{t('app.name')}</span>
        <NavLinks className="sidebar__nav" />
      </aside>
      <div className="shell__main">
        <header className="page-header">
          <span className="tagline">{t('app.tagline')}</span>
          <RoleSwitcher />
          <NotificationBell />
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
