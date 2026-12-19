import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { type Job, JobsApiContext } from './jobsApi';
import { PhotoProof } from './PhotoProof';

/** At the Site: Hand-over with a photo (tracking stops), or discard in transit with a
 *  Reason (D75, D89). Only for a Picked Up Job. */
export function HandoverStep({ job, onDone }: { job: Job; onDone: () => void }) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const [discarding, setDiscarding] = useState(false);
  const [reason, setReason] = useState('');
  const [failed, setFailed] = useState(false);

  async function discard() {
    setFailed(false);
    try {
      await jobsApi.discard(job.jobId, reason.trim());
      onDone();
    } catch {
      setFailed(true);
    }
  }

  return (
    <div className="jt-card" role="region" aria-label={t('jobs.handover.title')}>
      <h2>{t('jobs.handover.title')}</h2>
      <p>{t('jobs.handover.hint', { count: job.platesActual ?? job.plates })}</p>
      <PhotoProof
        jobId={job.jobId}
        kind="HANDOVER"
        takeLabel={t('jobs.handover.takePhoto')}
        onSend={async (body) => {
          await jobsApi.handover(job.jobId, body);
          onDone();
        }}
      />
      {discarding ? (
        <div className="jt-sheet">
          <label>
            {t('jobs.discard.reason')}
            <input value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <button type="button" disabled={!reason.trim()} onClick={() => void discard()}>
            {t('jobs.discard.confirm')}
          </button>
          <button type="button" onClick={() => setDiscarding(false)}>
            {t('offers.back')}
          </button>
        </div>
      ) : (
        <button type="button" onClick={() => setDiscarding(true)}>
          {t('jobs.discard.open')}
        </button>
      )}
      {failed && <p role="alert">{t('jobs.failed')}</p>}
    </div>
  );
}
