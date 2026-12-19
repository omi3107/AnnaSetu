import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { useInbox } from './InboxContext';
import { notificationText } from './NotificationsPage';

/** Banner for a new notification while the app is open; action-needed stays until handled. */
export function NotificationToast() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const box = useInbox();
  const n = box?.toast;
  if (!box || !n) return null;
  const open = () => {
    box.dismissToast();
    void box.markRead(n.notificationId).catch(() => {});
    void navigate(n.deepLink);
  };
  return (
    <div
      className={`nt-toast${n.actionNeeded ? ' nt-toast--action' : ''}`}
      role={n.actionNeeded ? 'alert' : 'status'}
    >
      <button type="button" className="nt-row" onClick={open}>
        {notificationText(t, n)}
      </button>
      <button type="button" className="nt-close" aria-label={t('notifications.dismiss')} onClick={box.dismissToast}>
        ×
      </button>
    </div>
  );
}
