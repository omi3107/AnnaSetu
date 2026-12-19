import { useCallback, useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { realtime, type RealtimeClient, useLiveResource } from '../../lib/realtime';
import { useAuth } from '../accounts-roles';
import { ImpactSummary } from '../impact-dashboard/ImpactSummary';
import { formatTime } from '../food-safety/format';
import { OrgJobsMap } from '../jobs-tracking';
import { notificationText } from '../notifications';
import { type OrgOverview, SiteApiContext } from './siteApi';
import './siteOps.css';

/** Org Admin overview (spec "Org Admin overview"; D27, D92). Works on phone and desktop. */
export function OrgOverviewPage({ client = realtime }: { client?: RealtimeClient }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const { activeRole } = useAuth();
  const siteApi = useContext(SiteApiContext);
  const orgId = activeRole?.role === 'ORG_ADMIN' ? (activeRole.scopeId ?? null) : null;
  const load = useCallback(() => siteApi.overview(orgId ?? ''), [siteApi, orgId]);
  const live = useLiveResource<OrgOverview>(orgId ? { inbox: true } : null, load, { client });

  if (!orgId) {
    return (
      <section className="so-page">
        <h1>{t('org.title')}</h1>
        <p>{t('org.needRole')}</p>
      </section>
    );
  }
  const data = live.data;
  if (!data) {
    if (live.error === undefined) return <p className="so-page" aria-busy="true">{t('org.loading')}</p>;
    return (
      <section className="so-page" role="alert">
        <p>{t('org.failed')}</p>
        <button type="button" onClick={() => void live.refresh()}>
          {t('foodSafety.retry')}
        </button>
      </section>
    );
  }

  return (
    <section className="so-page so-overview">
      <h1>{t('org.title')}</h1>
      <div className="so-panel">
        <h2>{t('org.sites')}</h2>
        {data.sites.length === 0 ? (
          <p>{t('org.noSites')}</p>
        ) : (
          <ul className="so-list">
            {data.sites.map((s) => {
              const gap = s.gaps.missingHeadcount || s.gaps.unansweredOffers;
              const label = s.name ?? s.area ?? s.siteId;
              return (
                <li key={s.siteId} className={`so-card${gap ? ' so-gap' : ''}`} aria-label={label}>
                  <h3>{label}</h3>
                  {s.next ? (
                    <p>
                      {t('org.next', { name: s.next.name, start: s.next.start })} ·{' '}
                      {t('site.headcount')} {s.next.headcount ?? '—'} · {t('site.need')} {s.next.need}
                      {s.next.estimated && <span className="so-badge so-badge--estimated">{t('site.estimated')}</span>}
                    </p>
                  ) : (
                    <p>{t('site.noMealServices')}</p>
                  )}
                  {s.paused && s.offersPausedUntil && (
                    <p>{t('site.pausedUntil', { time: formatTime(s.offersPausedUntil, lang) })}</p>
                  )}
                  <p>{t('site.pendingOffers', { count: s.pendingOffers })}</p>
                  {s.gaps.missingHeadcount && <p className="so-prompt">{t('org.gapHeadcount')}</p>}
                  {s.gaps.unansweredOffers && <p className="so-prompt">{t('org.gapOffers')}</p>}
                  <Link to={`/site/${encodeURIComponent(s.siteId)}`}>{t('org.actForSite', { site: label })}</Link>
                </li>
              );
            })}
          </ul>
        )}
      </div>
      <div className="so-panel">
        <h2>{t('org.volunteers')}</h2>
        <ul className="so-list">
          {data.volunteers.map((v) => (
            <li key={v.userId}>
              {v.name ?? t('org.volunteer')} · {t(`org.status.${v.status}`)}
            </li>
          ))}
        </ul>
      </div>
      <div className="so-panel">
        <h2>{t('org.jobs', { count: data.activeJobs })}</h2>
        <OrgJobsMap orgId={orgId} client={client} />
      </div>
      <div className="so-panel">
        <h2>{t('org.feed')}</h2>
        {data.feed.length === 0 ? (
          <p>{t('org.feedEmpty')}</p>
        ) : (
          <ul className="so-list">
            {data.feed.map((n) => (
              <li key={n.notificationId} className={n.actionNeeded ? 'so-prompt' : undefined}>
                {formatTime(n.at, lang)} · {notificationText(t, n)}
              </li>
            ))}
          </ul>
        )}
      </div>
      <ImpactSummary />
    </section>
  );
}
