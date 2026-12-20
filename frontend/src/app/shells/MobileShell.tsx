import { useTranslation } from 'react-i18next';
import { Link, Outlet, useLocation } from 'react-router';
import { Icon } from '../../design';
import { RoleSwitcher, SuspendedBanner, useAuth } from '../../features/accounts-roles';
import { NotificationBell, NotificationToast } from '../../features/notifications';
import { LanguageSwitch } from '../../i18n/LanguageSwitch';
import { LIST_FOOD, LIST_FOOD_PATHS } from '../navigation';
import { Brand } from './Brand';
import { NavLinks } from './NavLinks';

/** Phone layout, Material 3 patterns: top app bar, content, bottom navigation bar. */
export function MobileShell() {
  const { t } = useTranslation();
  const { me, activeRole } = useAuth();
  const { pathname } = useLocation();
  const listFood = activeRole?.role === 'DONOR' && LIST_FOOD_PATHS.includes(pathname);
  return (
    <div className="shell shell--mobile" data-shell="mobile">
      <header className="top-app-bar">
        <Brand />
        <RoleSwitcher />
        {me && <NotificationBell />}
        <LanguageSwitch />
      </header>
      <main className={listFood ? 'shell__content shell__content--fab' : 'shell__content'}>
        <SuspendedBanner />
        <Outlet />
        <NotificationToast />
      </main>
      {listFood && (
        <Link to={LIST_FOOD.path} className="fab">
          <Icon name={LIST_FOOD.icon} />
          {t(LIST_FOOD.labelKey)}
        </Link>
      )}
      <NavLinks className="navigation-bar" />
    </div>
  );
}
