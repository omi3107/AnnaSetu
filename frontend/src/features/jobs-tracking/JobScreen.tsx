import { useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { SpoilageClock } from '../food-safety';
import { formatTime } from '../food-safety/format';
import { type Job, JobsApiContext } from './jobsApi';
import { HandoverStep } from './HandoverStep';
import { PickupSheet } from './PickupSheet';
import { useTracking } from './useTracking';

export function mapsUrl(p: { lat: number; lng: number }): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`;
}

/** The Volunteer's current Job (spec: Volunteer Job screen). */
export function JobScreen({ job, onChanged }: { job: Job; onChanged: () => void }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const jobsApi = useContext(JobsApiContext);
  const tracking = useTracking(job);
  const [dropping, setDropping] = useState(false);
  const [reason, setReason] = useState('');
  const [failed, setFailed] = useState(false);
  const [atPickup, setAtPickup] = useState(false);

  async function release() {
    setFailed(false);
    try {
      await jobsApi.release(job.jobId, reason.trim());
      onChanged();
    } catch {
      setFailed(true);
    }
  }

  if (atPickup && job.state === 'ASSIGNED') {
    return (
      <PickupSheet
        job={job}
        onBack={() => setAtPickup(false)}
        onSplitRecorded={onChanged}
        onDone={() => {
          setAtPickup(false);
          onChanged();
        }}
      />
    );
  }

  async function startTrip() {
    setFailed(false);
    try {
      await jobsApi.startTrip(job.jobId);
      onChanged();
    } catch {
      setFailed(true);
    }
  }

  return (
    <section className="jt-page">
      <h1>{t('jobs.yourJob', { count: job.plates })}</h1>
      <p>{t(`jobs.state.${job.state}`)}</p>
      {tracking === 'on' && <p role="status">{t('jobs.trackingOn')}</p>}
      {tracking === 'paused' && (
        <p role="alert" className="jt-notice">
          {t('jobs.trackingPaused')}
        </p>
      )}
      {job.expectedArrival && job.leg && <p>{t('jobs.arrival', { time: formatTime(job.expectedArrival, lang) })}</p>}
      {job.state === 'ASSIGNED' && !job.tripStartedAt && (
        <button type="button" onClick={() => void startTrip()}>
          {t('jobs.startTrip')}
        </button>
      )}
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
      {job.state === 'PICKED_UP' && <HandoverStep job={job} onDone={onChanged} />}
      {job.state === 'ASSIGNED' && (
        <button type="button" onClick={() => setAtPickup(true)}>
          {t('jobs.pickup.open')}
        </button>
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
