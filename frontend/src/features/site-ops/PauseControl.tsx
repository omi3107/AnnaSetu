import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatTime } from '../food-safety/format';

interface Props {
  paused: boolean;
  until: string | null;
  online: boolean;
  onChange(paused: boolean, reason?: string): Promise<void>;
}

/** "Pause Offers" switch; resumes by itself at the next Meal Service day (D92). */
export function PauseControl({ paused, until, online, onChange }: Props) {
  const { t, i18n } = useTranslation();
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  const change = async (next: boolean) => {
    setBusy(true);
    setFailed(false);
    try {
      await onChange(next, next ? reason.trim() || undefined : undefined);
      setAsking(false);
      setReason('');
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  if (paused) {
    return (
      <div className="so-banner" role="status">
        <p>{t('site.pausedUntil', { time: until ? formatTime(until, i18n.language) : '' })}</p>
        <button type="button" disabled={!online || busy} onClick={() => void change(false)}>
          {t('site.resume')}
        </button>
        {failed && <p role="alert">{t('site.saveFailed')}</p>}
      </div>
    );
  }
  if (!asking) {
    return (
      <button type="button" disabled={!online} onClick={() => setAsking(true)}>
        {t('site.pause')}
      </button>
    );
  }
  return (
    <div className="so-card">
      <label>
        {t('site.pauseReason')}
        <input value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} />
      </label>
      <p className="so-muted">{t('site.pauseHint')}</p>
      <button type="button" disabled={!online || busy} onClick={() => void change(true)}>
        {t('site.pauseConfirm')}
      </button>
      <button type="button" onClick={() => setAsking(false)}>
        {t('site.cancel')}
      </button>
      {failed && <p role="alert">{t('site.saveFailed')}</p>}
    </div>
  );
}
