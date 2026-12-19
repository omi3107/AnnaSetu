import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { SpoilageClock } from '../food-safety';
import { type Job, JobsApiContext } from './jobsApi';

export function mapsUrl(p: { lat: number; lng: number }): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`;
}

/** The Volunteer's current Job (spec: Volunteer Job screen). */
export function JobScreen({ job, onChanged }: { job: Job; onChanged: () => void }) {
  const { t } = useTranslation();
  const jobsApi = useContext(JobsApiContext);
  const [dropping, setDropping] = useState(false);
  const [reason, setReason] = useState('');
  const [failed, setFailed] = useState(false);

  async function release() {
    setFailed(false);
    try {
      await jobsApi.release(job.jobId, reason.trim());
      onChanged();
    } catch {
      setFailed(true);
    }
  }

  return (
    <section className="jt-page">
      <h1>{t('jobs.yourJob', { count: job.plates })}</h1>
      <p>{t(`jobs.state.${job.state}`)}</p>
      <SpoilageClock safeUntil={job.safeUntil} startedAt={job.assignedAt} />
      {job.pickupAddress && (
        <p>
          {t('jobs.pickupAt', { place: job.pickupAddress.line1 ?? job.pickupArea ?? '' })}{' '}
          <a href={mapsUrl(job.pickupAddress)} target="_blank" rel="noreferrer">
            {t('jobs.navigate')}
          </a>
        </p>
      )}
      {job.siteLocation && (
        <p>
          {t('jobs.deliverTo', { place: job.siteName ?? job.siteArea ?? '' })}{' '}
          <a href={mapsUrl(job.siteLocation)} target="_blank" rel="noreferrer">
            {t('jobs.navigate')}
          </a>
        </p>
      )}
      {job.state === 'ASSIGNED' &&
        (dropping ? (
          <div className="jt-sheet">
            <label>
              {t('jobs.dropReason')}
              <input value={reason} onChange={(e) => setReason(e.target.value)} />
            </label>
            <button type="button" disabled={!reason.trim()} onClick={() => void release()}>
              {t('jobs.confirmDrop')}
            </button>
            <button type="button" onClick={() => setDropping(false)}>
              {t('offers.back')}
            </button>
          </div>
        ) : (
          <button type="button" onClick={() => setDropping(true)}>
            {t('jobs.dropOut')}
          </button>
        ))}
      {failed && <p role="alert">{t('jobs.failed')}</p>}
    </section>
  );
}
