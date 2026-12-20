import { useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Timeline } from '../../design';
import { SpoilageClock } from '../food-safety';
import { formatTime } from '../food-safety/format';
import { type Job, JobsApiContext } from './jobsApi';
import { HandoverStep } from './HandoverStep';
import { PickupSheet } from './PickupSheet';
import { useTracking } from './useTracking';
import { LiveMap, type MapPoint } from './LiveMap';

/** In-app route view on the AWS Location map: the destination plus the Volunteer's own position. */
function RouteMap({ to, label }: { to: { lat: number; lng: number }; label: string }) {
  const { t } = useTranslation();
  const [me, setMe] = useState<{ lat: number; lng: number } | null>(null);
  useEffect(() => {
    if (!navigator.geolocation) return;
    const id = navigator.geolocation.watchPosition((p) => setMe({ lat: p.coords.latitude, lng: p.coords.longitude }), () => undefined, { enableHighAccuracy: true });
    return () => navigator.geolocation.clearWatch(id);
  }, []);
  const points: MapPoint[] = [{ id: 'to', lat: to.lat, lng: to.lng, label }];
  if (me) points.push({ id: 'me', ...me, label: t('jobs.you') });
  return <LiveMap points={points} />;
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
  const [route, setRoute] = useState<'pickup' | 'site' | null>(null);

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
      <Timeline
        label={t('jobs.pickup.title')}
        steps={[t('jobs.step.claimed'), t('jobs.step.pickup'), t('jobs.step.delivery'), t('jobs.step.done')]}
        current={job.state === 'DELIVERED' ? 4 : job.state === 'HANDED_OVER' ? 3 : job.state === 'PICKED_UP' ? 2 : 1}
      />
      <p><span className="chip">{t(`jobs.state.${job.state}`)}</span></p>
      {tracking === 'on' && <p role="status">{t('jobs.trackingOn')}</p>}
      {tracking === 'paused' && (
        <p role="alert" className="jt-notice">
          {t('jobs.trackingPaused')}
        </p>
      )}
      {job.expectedArrival && job.leg && <p>{t('jobs.arrival', { time: formatTime(job.expectedArrival, lang) })}</p>}
      {job.state === 'ASSIGNED' && !job.tripStartedAt && (
        <button type="button" className="primary" onClick={() => void startTrip()}>
          {t('jobs.startTrip')}
        </button>
      )}
      <SpoilageClock safeUntil={job.safeUntil} startedAt={job.assignedAt} />
      {job.pickupAddress && (
        <p className="jt-place">
          {t('jobs.pickupAt', { place: job.pickupAddress.line1 ?? job.pickupArea ?? '' })}{' '}
          <button type="button" aria-expanded={route === 'pickup'} onClick={() => setRoute(route === 'pickup' ? null : 'pickup')}>
            {t('jobs.navigate')}
          </button>
        </p>
      )}
      {route === 'pickup' && job.pickupAddress && <RouteMap to={job.pickupAddress} label={job.pickupAddress.line1 ?? job.pickupArea ?? ''} />}
      {job.siteLocation && (
        <p className="jt-place">
          {t('jobs.deliverTo', { place: job.siteName ?? job.siteArea ?? '' })}{' '}
          <button type="button" aria-expanded={route === 'site'} onClick={() => setRoute(route === 'site' ? null : 'site')}>
            {t('jobs.navigate')}
          </button>
        </p>
      )}
      {route === 'site' && job.siteLocation && <RouteMap to={job.siteLocation} label={job.siteName ?? job.siteArea ?? ''} />}
      {job.state === 'PICKED_UP' && <HandoverStep job={job} onDone={onChanged} />}
      {job.state === 'ASSIGNED' && (
        <button type="button" className="primary jt-main" onClick={() => setAtPickup(true)}>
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
