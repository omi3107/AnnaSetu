import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ConflictError } from '../../lib/api';
import { type DecisionBody, MAX_REASON_CHARS, PRESET_REASONS, type Verdict } from './types';
import './foodSafety.css';

export interface DecisionSheetProps {
  verdict: Verdict;
  expired: boolean;
  /** Sends the shared Decision body (api.md §1); throws ApiError on failure. */
  onDecide: (body: DecisionBody) => Promise<void>;
  /** Reload the item after "Someone already acted" (409). */
  onRefresh?: () => void;
  /** Decisions need the server: nothing is queued offline. Defaults to `navigator.onLine`. */
  online?: boolean;
}

type Mode = 'choose' | 'accept-reason' | 'reject-reason';
type Status = 'idle' | 'submitting' | 'conflict' | 'error';

/** "I accept" / "I reject" with a Reason (D6, D10, D61). Unsafe or Expired food needs an explicit accept + Reason. */
export function DecisionSheet({ verdict, expired, onDecide, onRefresh, online }: DecisionSheetProps) {
  const { t } = useTranslation();
  const isOnline = online ?? (typeof navigator === 'undefined' ? true : navigator.onLine);
  const risky = verdict === 'UNSAFE' || expired;
  const [mode, setMode] = useState<Mode>('choose');
  const [status, setStatus] = useState<Status>('idle');
  const [preset, setPreset] = useState<string>('');
  const [text, setText] = useState('');
  const [last, setLast] = useState<DecisionBody | null>(null);

  async function submit(body: DecisionBody) {
    setLast(body);
    setStatus('submitting');
    try {
      await onDecide(body);
      setStatus('idle');
    } catch (e) {
      setStatus(e instanceof ConflictError ? 'conflict' : 'error');
    }
  }

  if (!isOnline) {
    return (
      <section className="fs-card" role="status">
        <p>{t('foodSafety.decision.offline')}</p>
      </section>
    );
  }
  if (status === 'conflict') {
    return (
      <section className="fs-card" role="alert">
        <p>{t('foodSafety.decision.conflict')}</p>
        {onRefresh && (
          <button type="button" onClick={onRefresh}>
            {t('foodSafety.decision.refresh')}
          </button>
        )}
      </section>
    );
  }

  const busy = status === 'submitting';
  const reason = preset === 'OTHER' || mode === 'accept-reason' ? text.trim() : preset;

  return (
    <section className="fs-card" aria-label={t('foodSafety.decision.title')} aria-busy={busy}>
      {risky && (
        <p className="fs-banner fs-banner--unsafe" role="note">
          {t('foodSafety.decision.warning')}
        </p>
      )}
      {status === 'error' && (
        <p role="alert">
          {t('foodSafety.decision.error')}{' '}
          {last && (
            <button type="button" onClick={() => void submit(last)}>
              {t('foodSafety.retry')}
            </button>
          )}
        </p>
      )}

      {mode === 'choose' && (
        <div className="fs-actions">
          <button
            type="button"
            disabled={busy}
            onClick={() => (risky ? setMode('accept-reason') : void submit({ decision: 'ACCEPT' }))}
          >
            {t('foodSafety.decision.accept')}
          </button>
          <button type="button" disabled={busy} onClick={() => setMode('reject-reason')}>
            {t('foodSafety.decision.reject')}
          </button>
        </div>
      )}

      {mode === 'reject-reason' && (
        <fieldset disabled={busy}>
          <legend>{t('foodSafety.decision.rejectReason')}</legend>
          {[...PRESET_REASONS, 'OTHER'].map((code) => (
            <label key={code} className="fs-option">
              <input
                type="radio"
                name="reason"
                value={code}
                checked={preset === code}
                onChange={() => setPreset(code)}
              />
              {t(`foodSafety.decision.preset.${code as (typeof PRESET_REASONS)[number] | 'OTHER'}`)}
            </label>
          ))}
          {preset === 'OTHER' && <ReasonText value={text} onChange={setText} />}
        </fieldset>
      )}

      {mode === 'accept-reason' && (
        <fieldset disabled={busy}>
          <legend>{t('foodSafety.decision.acceptReason')}</legend>
          <ReasonText value={text} onChange={setText} />
        </fieldset>
      )}

      {mode !== 'choose' && (
        <div className="fs-actions">
          <button
            type="button"
            disabled={busy || !reason}
            onClick={() =>
              void submit({ decision: mode === 'reject-reason' ? 'REJECT' : 'ACCEPT', reason })
            }
          >
            {busy
              ? t('foodSafety.decision.submitting')
              : t(mode === 'reject-reason' ? 'foodSafety.decision.confirmReject' : 'foodSafety.decision.confirmAccept')}
          </button>
          <button type="button" disabled={busy} onClick={() => setMode('choose')}>
            {t('foodSafety.decision.back')}
          </button>
        </div>
      )}
    </section>
  );
}

function ReasonText({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const { t } = useTranslation();
  return (
    <label className="fs-field">
      {t('foodSafety.decision.reasonLabel')}
      <textarea maxLength={MAX_REASON_CHARS} value={value} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
}
