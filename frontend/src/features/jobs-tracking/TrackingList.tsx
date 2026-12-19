import { type ReactNode, useCallback, useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatTime } from '../food-safety/format';
import { type Job, JobsApiContext } from './jobsApi';
import { LiveMap } from './LiveMap';

const POLL_MS = 5_000;

/** Volunteers on their way: the map shows a Volunteer only on the caller's leg (D27). */
export function TrackingList({
  load,
  actions,
}: {
  load: () => Promise<Job[]>;
  /** Extra controls per Job, e.g. the Site In-charge's Delivery Decision. */
  actions?: (job: Job, refresh: () => void) => ReactNode;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [failed, setFailed] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setJobs(await load());
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [load]);

  useEffect(() => {
    void refresh();
    const id = setInterval(() => void refresh(), POLL_MS);
    return () => clearInterval(id);
  }, [refresh]);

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
  return <TrackingList load={load} />;
}
