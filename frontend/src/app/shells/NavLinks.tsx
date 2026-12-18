import { useTranslation } from 'react-i18next';
import { NavLink } from 'react-router';
import { NAV_ITEMS } from '../navigation';

export function NavLinks({ className }: { className: string }) {
  const { t } = useTranslation();
  return (
    <nav className={className} aria-label={t('nav.label')}>
      {NAV_ITEMS.map((item) => (
        <NavLink key={item.path} to={item.path} end={item.path === '/'} className="nav-link">
          {t(item.labelKey)}
        </NavLink>
      ))}
    </nav>
  );
}
