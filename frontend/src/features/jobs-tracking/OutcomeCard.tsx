import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { type Job, JobsApiContext, type SiteOutcome } from './jobsApi';

/** Site In-charge: after Delivery, record Served / partly / Discarded, now or later
 *  (D53, D89). Until then the Job shows "not recorded" and never counts as Served. */
export function OutcomeCard({ job, onChanged }: { job: Job; onChanged: () => void }) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const plates = job.platesDelivered ?? job.platesActual ?? job.plates;
  const [choice, setChoice] = useState<SiteOutcome | null>(null);
  const [served, setServed] = useState(Math.max(1, plates - 1));
  const [reason, setReason] = useState('');
  const [failed, setFailed] = useState(false);
  if (job.state !== 'DELIVERED') return null;

  if (job.siteOutcome && job.siteOutcome !== 'NOT_RECORDED') {
    return (
      <p role="status">
        {t(`jobs.outcome.summary.${job.siteOutcome}`, { count: job.platesServed ?? 0 })}
        {job.outcomeReason && ` · ${job.outcomeReason}`}
      </p>
    );
  }

  const needsReason = choice !== null && choice !== 'SERVED';
  const servedOk = choice !== 'PARTLY_SERVED' || (Number.isInteger(served) && served >= 1 && served < plates);
  const ready = choice !== null && servedOk && (!needsReason || reason.trim() !== '');

  async function send() {
    if (!choice) return;
    setFailed(false);
    try {
      await jobsApi.siteOutcome(job.jobId, {
        outcome: choice,
        ...(choice === 'PARTLY_SERVED' ? { platesServed: served } : {}),
        ...(needsReason ? { reason: reason.trim() } : {}),
      });
      onChanged();
    } catch {
      setFailed(true);
    }
  }

  return (
    <div className="jt-delivery" role="region" aria-label={t('jobs.outcome.title')}>
      <h3>{t('jobs.outcome.title')}</h3>
      <p className="jt-notice">{t('jobs.outcome.pending', { count: plates })}</p>
      <div className="jt-choices">
        {(plates > 1 ? (['SERVED', 'PARTLY_SERVED', 'DISCARDED'] as const) : (['SERVED', 'DISCARDED'] as const)).map((o) => (
          <button key={o} type="button" aria-pressed={choice === o} onClick={() => setChoice(o)}>
            {t(`jobs.outcome.choice.${o}`)}
          </button>
        ))}
      </div>
      {choice === 'PARTLY_SERVED' && (
        <label>
          {t('jobs.outcome.howMany')}
          <input type="number" min={1} max={plates - 1} value={served} onChange={(e) => setServed(Number(e.target.value))} />
        </label>
      )}
      {needsReason && (
        <label>
          {t('jobs.outcome.reason')}
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      )}
      {choice && (
        <button type="button" disabled={!ready} onClick={() => void send()}>
          {t('jobs.outcome.save')}
        </button>
      )}
      {failed && <p role="alert">{t('jobs.failed')}</p>}
    </div>
  );
}
