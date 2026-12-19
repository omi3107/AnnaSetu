import { useCallback, useContext, useEffect, useState } from 'react';
import { SpoilageClock } from '../food-safety';
import { useTranslation } from 'react-i18next';
import { formatTime } from '../food-safety/format';
import { JobsApiContext, type OrgActiveJobs } from './jobsApi';
import { LiveMap, type MapPoint } from './LiveMap';

const POLL_MS = 5_000; // WebSocket fallback until the Notifier pushes positions

/** Org Admin: all active Jobs of the Organization on one live map, with each
 *  Volunteer's leg and Expected Arrival (D27, D92). Embedded by the site-ops Org overview. */
export function OrgJobsMap({ orgId }: { orgId: string }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const jobsApi = useContext(JobsApiContext);
  const [data, setData] = useState<OrgActiveJobs | null>(null);
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setData(await jobsApi.orgActiveJobs(orgId));
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [jobsApi, orgId]);

  useEffect(() => {
    void refresh();
    const id = setInterval(() => void refresh(), POLL_MS);
    return () => clearInterval(id);
  }, [refresh]);

  if (!data) return failed ? <p role="alert">{t('jobs.failed')}</p> : <p aria-busy="true">{t('jobs.loading')}</p>;
  const area = (siteId: string) => data.sites.find((s) => s.siteId === siteId)?.area ?? siteId;
  const points: MapPoint[] = [
    ...data.sites.flatMap((s) => (s.location ? [{ id: `site-${s.siteId}`, ...s.location, label: s.name ?? s.area ?? s.siteId }] : [])),
    ...data.items.flatMap((j) =>
      j.position ? [{ id: j.jobId, lat: j.position.lat, lng: j.position.lng, label: t('jobs.plates', { count: j.plates }) }] : [],
    ),
  ];
  return (
    <section className="jt-tracking" aria-label={t('jobs.org.title')}>
      <h2>{t('jobs.org.title')}</h2>
      <LiveMap points={points} />
      {failed && <p role="alert">{t('jobs.failed')}</p>}
      {data.items.length === 0 ? (
        <p>{t('jobs.org.none')}</p>
      ) : (
        <ul className="jt-list">
          {data.items.map((j) => (
            <li key={j.jobId} className="jt-card">
              <button type="button" className="jt-row" aria-expanded={open === j.jobId} onClick={() => setOpen(open === j.jobId ? null : j.jobId)}>
                {t('jobs.plates', { count: j.plates })} · {t('jobs.org.toSite', { area: area(j.siteId) })} · {t(`jobs.state.${j.state}`)}
                {j.simulated && <span className="jt-tag"> {t('jobs.simulated')}</span>}
              </button>
              {open === j.jobId && (
                <div className="jt-detail">
                  <p>{t('jobs.org.from', { area: j.pickupArea ?? '' })}</p>
                  <SpoilageClock safeUntil={j.safeUntil} startedAt={j.assignedAt} />
                </div>
              )}
              {j.leg && <p>{t(`jobs.org.leg.${j.leg}`)}</p>}
              {j.leg && j.expectedArrival && <p>{t('jobs.arrival', { time: formatTime(j.expectedArrival, lang) })}</p>}
              {j.position?.stale && <p>{t('jobs.lastSeen', { time: formatTime(j.position.at, lang) })}</p>}
              {j.arrivalCaution && (
                <p role="note" className="jt-notice">
                  {t('jobs.arrivalCaution')}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
