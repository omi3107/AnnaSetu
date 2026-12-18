import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { MAX_REASON_CHARS } from '../food-safety';

export type RemainderAction = 'KEEP_TRYING' | 'DISCARD';

export interface RemainderSheetProps {
  plates: number;
  /** Sends `POST /listings/{id}/remainder`; throws ApiError on failure. */
  onChoose: (action: RemainderAction, reason?: string) => Promise<void>;
}

/** No Site can take the rest: the Donor keeps trying or discards with a Reason (D23, D87). Never automatic. */
export function RemainderSheet({ plates, onChoose }: RemainderSheetProps) {
  const { t } = useTranslation();
  const [discarding, setDiscarding] = useState(false);
  const [reason, setReason] = useState('');
  const [status, setStatus] = useState<'idle' | 'sending' | 'error'>('idle');

  async function send(action: RemainderAction, text?: string) {
    setStatus('sending');
    try {
      await onChoose(action, text);
      setStatus('idle');
    } catch {
      setStatus('error');
    }
  }

  const busy = status === 'sending';
  return (
    <section className="mo-card mo-card--caution" role="alertdialog" aria-labelledby="mo-remainder-title">
      <h2 id="mo-remainder-title">{t('progress.exhausted', { count: plates })}</h2>
      {status === 'error' && <p role="alert">{t('progress.failed')}</p>}
      {!discarding ? (
        <>
          <button type="button" disabled={busy} onClick={() => void send('KEEP_TRYING')}>
            {t('progress.keepTrying')}
          </button>
          <button type="button" disabled={busy} onClick={() => setDiscarding(true)}>
            {t('progress.discard')}
          </button>
        </>
      ) : (
        <>
          <label>
            {t('progress.discardReason')}
            <textarea maxLength={MAX_REASON_CHARS} value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <button type="button" disabled={busy || !reason.trim()} onClick={() => void send('DISCARD', reason.trim())}>
            {t('progress.discardConfirm', { count: plates })}
          </button>
          <button type="button" disabled={busy} onClick={() => setDiscarding(false)}>
            {t('progress.back')}
          </button>
        </>
      )}
    </section>
  );
}
