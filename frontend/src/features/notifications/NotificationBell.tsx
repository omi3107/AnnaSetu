import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useInbox } from './InboxContext';

/** Header bell with the unread count for the active role. */
export function NotificationBell() {
  const { t } = useTranslation();
  const box = useInbox();
  const unread = box?.inbox?.unread ?? 0;
  return (
    <Link to="/notifications" className="nt-bell" aria-label={t('notifications.bell', { count: unread })}>
      <span aria-hidden="true">🔔</span>
      {unread > 0 && <span className="nt-badge">{unread > 99 ? '99+' : unread}</span>}
    </Link>
  );
}
