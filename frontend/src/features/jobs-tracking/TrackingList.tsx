import { type ReactNode, useCallback, useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { realtime, type RealtimeClient, type Subject, useLiveResource } from '../../lib/realtime';
import { formatTime } from '../food-safety/format';
import { type Job, JobsApiContext } from './jobsApi';
import { LiveMap } from './LiveMap';
import { useWatchJobs } from './useWatchJobs';

/** Volunteers on their way: the map shows a Volunteer only on the caller's leg (D27). */
export function TrackingList({
  load,
  subject,
  watchJobs = false,
  client = realtime,
  actions,
}: {
  load: () => Promise<Job[]>;
  /** What to watch live (D64); polled every 5 s while the socket is down. */
  subject: Subject;
  /** Also watch each listed Job (positions), when `subject` doesn't cover them. */
  watchJobs?: boolean;
  client?: RealtimeClient;
  /** Extra controls per Job, e.g. the Site In-charge's Delivery Decision. */
  actions?: (job: Job, refresh: () => void) => ReactNode;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const live = useLiveResource(subject, load, { client });
  const jobs = live.data ?? null;
  const failed = live.error !== undefined;
  const refresh = live.refresh;
  useWatchJobs(watchJobs && jobs ? jobs.map((j) => j.jobId) : [], client, refresh);

  if (!jobs) return failed ? <p role="alert">{t('jobs.failed')}</p> : null;
  if (jobs.length === 0) return <p>{t('jobs.waitingVolunteers')}</p>;
  const points = jobs
    .filter((j) => j.position)
    .map((j) => ({ id: j.jobId, lat: j.position!.lat, lng: j.position!.lng, label: t('jobs.plates', { count: j.plates }) }));
  return (
    <div className="jt-tracking">
      {points.length > 0 && <LiveMap points={points} />}
      <ul className="jt-list">
        {jobs.map((j) => (
          <li key={j.jobId} className="jt-card">
            <p>
              {t('jobs.plates', { count: j.plates })} · {t(`jobs.state.${j.state}`)}
              {j.simulated && <span className="jt-tag"> {t('jobs.simulated')}</span>}
            </p>
            {j.position && j.expectedArrival && <p>{t('jobs.arrival', { time: formatTime(j.expectedArrival, lang) })}</p>}
            {j.position?.stale && <p>{t('jobs.lastSeen', { time: formatTime(j.position.at, lang) })}</p>}
            {j.arrivalCaution && (
              <p role="note" className="jt-notice">
                {t('jobs.arrivalCaution')}
              </p>
            )}
            {actions?.(j, () => void refresh())}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Donor: Volunteers coming to pick up this Listing. */
export function ListingTracking({ listingId }: { listingId: string }) {
  const jobsApi = useContext(JobsApiContext);
  const load = useCallback(() => jobsApi.listingJobs(listingId), [jobsApi, listingId]);
  return <TrackingList load={load} subject={{ listingId }} />;
}
