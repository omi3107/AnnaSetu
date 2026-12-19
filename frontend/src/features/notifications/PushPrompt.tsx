import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '../../lib/api';
import { enablePush, markPushAsked, pushAsked, type PushState, pushState } from '../../lib/push';

export interface PushPromptProps {
  /** Asks permission and subscribes; defaults to the real browser flow. */
  enable?: () => Promise<PushState>;
}

const defaultEnable = () => enablePush(api, import.meta.env.VITE_VAPID_PUBLIC_KEY);

/**
 * Asks for push permission at a useful moment (first Availability on, first Offer
 * inbox visit), never on first load; once dismissed it stays quiet (spec).
 */
export function PushPrompt({ enable = defaultEnable }: PushPromptProps) {
  const { t } = useTranslation();
  const [state, setState] = useState<PushState>(pushState);
  const [hidden, setHidden] = useState(pushAsked);
  const [busy, setBusy] = useState(false);

  if (state === 'denied' && !hidden) {
    return (
      <p className="nt-prompt" role="status">
        {t('notifications.push.blocked')}{' '}
        <button type="button" onClick={() => setHidden(true)}>
          {t('notifications.push.ok')}
        </button>
      </p>
    );
  }
  if (state !== 'default' || hidden) return null;
  return (
    <section className="nt-prompt" aria-label={t('notifications.push.title')}>
      <p>{t('notifications.push.why')}</p>
      <button
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          try {
            const next = await enable();
            setState(next);
            if (next === 'granted') setHidden(true);
          } catch {
            setState(pushState());
          } finally {
            setBusy(false);
          }
        }}
      >
        {t('notifications.push.allow')}
      </button>{' '}
      <button
        type="button"
        onClick={() => {
          markPushAsked();
          setHidden(true);
        }}
      >
        {t('notifications.push.notNow')}
      </button>
    </section>
  );
}
