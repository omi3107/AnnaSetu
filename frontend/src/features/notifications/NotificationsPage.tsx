import type { TFunction } from 'i18next';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { useInbox } from './InboxContext';
import { type AppNotification, sortInbox } from './notificationsApi';
import './notifications.css';

/** Localised text from `type` + `params` (spec: templates per type). */
export function notificationText(t: TFunction, n: AppNotification): string {
  const params: Record<string, unknown> = { ...n.params };
  if (n.params?.decision === 'ACCEPT' || n.params?.decision === 'REJECT') {
    params.decision = t(`notifications.decision.${n.params.decision}`);
  }
  return t(`notifications.types.${n.type}` as 'notifications.types.default', {
    ...params,
    defaultValue: t('notifications.types.default'),
  });
}

function doneBy(t: TFunction, closedByRole: string | undefined): string {
  const role = (closedByRole ?? '').split(':')[0] ?? '';
  const who = ['DONOR', 'SITE_INCHARGE', 'VOLUNTEER', 'ORG_ADMIN', 'PLATFORM_ADMIN'].includes(role)
    ? t(`roles.${role}` as 'roles.DONOR')
    : t('notifications.system');
  return t('notifications.doneBy', { who });
}

function Item({ n, onOpen }: { n: AppNotification; onOpen: (n: AppNotification) => void }) {
  const { t, i18n } = useTranslation();
  const closed = n.actionNeeded && Boolean(n.closedAt);
  return (
    <li className={`nt-item${n.readAt ? '' : ' nt-item--unread'}${closed ? ' nt-item--closed' : ''}`}>
      <button type="button" className="nt-row" onClick={() => onOpen(n)}>
        <span>{notificationText(t, n)}</span>
        <time dateTime={n.at} className="nt-time">
          {new Date(n.at).toLocaleString(i18n.language, { hour: '2-digit', minute: '2-digit', day: 'numeric', month: 'short' })}
        </time>
        {closed && <span className="nt-done">{doneBy(t, n.closedByRole)}</span>}
      </button>
    </li>
  );
}

/** Inbox (bell): Needs action first, then the rest by time (spec states). */
export function NotificationsPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const box = useInbox();
  if (!box) return null;
  const { inbox, error, fromCache, updatedAt } = box;

  const open = (n: AppNotification) => {
    if (!n.readAt) void box.markRead(n.notificationId).catch(() => {});
    void navigate(n.deepLink);
  };

  let body;
  if (!inbox && error) {
    body = (
      <p role="alert">
        {t('notifications.error')}{' '}
        <button type="button" onClick={() => void box.refresh()}>
          {t('notifications.retry')}
        </button>
      </p>
    );
  } else if (!inbox) {
    body = <p>{t('notifications.loading')}</p>;
  } else if (inbox.items.length === 0) {
    body = <p>{t('notifications.empty')}</p>;
  } else {
    const { needsAction, rest } = sortInbox(inbox.items);
    body = (
      <>
        {needsAction.length > 0 && (
          <section aria-labelledby="nt-needs">
            <h2 id="nt-needs">{t('notifications.needsAction')}</h2>
            <ul className="nt-list">
              {needsAction.map((n) => (
                <Item key={n.notificationId} n={n} onOpen={open} />
              ))}
            </ul>
          </section>
        )}
        {rest.length > 0 && (
          <section aria-labelledby="nt-rest">
            <h2 id="nt-rest">{t('notifications.earlier')}</h2>
            <ul className="nt-list">
              {rest.map((n) => (
                <Item key={n.notificationId} n={n} onOpen={open} />
              ))}
            </ul>
          </section>
        )}
      </>
    );
  }

  return (
    <section className="nt-page">
      <header className="nt-header">
        <h1>{t('pages.notifications.title')}</h1>
        {inbox && inbox.unread > 0 && (
          <button type="button" onClick={() => void box.readAll().catch(() => {})}>
            {t('notifications.readAll')}
          </button>
        )}
      </header>
      {fromCache && updatedAt && (
        <p className="nt-offline" role="status">
          {t('notifications.offline', {
            time: new Date(updatedAt).toLocaleTimeString(i18n.language, { hour: '2-digit', minute: '2-digit' }),
          })}
        </p>
      )}
      {body}
    </section>
  );
}
