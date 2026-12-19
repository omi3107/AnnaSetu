import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '../../lib/api';
import { enablePush, type PushState, pushState } from '../../lib/push';
import { useAuth } from '../accounts-roles/AuthContext';

export interface NotificationSettingsProps {
  /** Asks permission and subscribes; defaults to the real browser flow. */
  enable?: () => Promise<PushState>;
  /** Browser push state; defaults to reading it from the browser. */
  initialPushState?: PushState;
}

const defaultEnable = () => enablePush(api, import.meta.env.VITE_VAPID_PUBLIC_KEY);

/** Email and push on/off plus this device's push permission (spec "Notification settings", D90). */
export function NotificationSettings({ enable = defaultEnable, initialPushState }: NotificationSettingsProps) {
  const { t } = useTranslation();
  const { me, setNotificationPrefs } = useAuth();
  const [push, setPush] = useState<PushState>(() => initialPushState ?? pushState());
  const [state, setState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');
  if (!me) return null;
  const prefs = me.notificationPrefs;

  async function save(next: typeof prefs) {
    setState('saving');
    try {
      await setNotificationPrefs(next);
      setState('saved');
    } catch {
      setState('error');
    }
  }

  return (
    <section className="nt-settings" aria-labelledby="nt-settings-title">
      <h2 id="nt-settings-title">{t('notifications.settings.title')}</h2>
      <p className="auth-muted">{t('notifications.settings.inApp')}</p>
      <label className="nt-toggle">
        <input
          type="checkbox"
          checked={prefs.email}
          disabled={state === 'saving'}
          onChange={(e) => save({ ...prefs, email: e.target.checked })}
        />
        {t('notifications.settings.email')}
      </label>
      {prefs.email && <p className="auth-muted">{t('notifications.settings.emailConfirm')}</p>}
      <label className="nt-toggle">
        <input
          type="checkbox"
          checked={prefs.push}
          disabled={state === 'saving'}
          onChange={(e) => save({ ...prefs, push: e.target.checked })}
        />
        {t('notifications.settings.push')}
      </label>
      {prefs.push && push === 'unsupported' && <p className="auth-muted">{t('notifications.push.unsupported')}</p>}
      {prefs.push && push === 'denied' && <p className="auth-muted">{t('notifications.push.blocked')}</p>}
      {prefs.push && push === 'default' && (
        <p>
          {t('notifications.push.why')}{' '}
          <button
            type="button"
            onClick={async () => {
              try {
                setPush(await enable());
              } catch {
                setPush(pushState());
              }
            }}
          >
            {t('notifications.push.allow')}
          </button>
        </p>
      )}
      {state === 'saved' && <p role="status">{t('notifications.settings.saved')}</p>}
      {state === 'error' && (
        <p role="alert" className="auth-error">
          {t('notifications.settings.saveFailed')}
        </p>
      )}
    </section>
  );
}
