import { useCallback, useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { realtime, type RealtimeClient, useLiveResource } from '../../lib/realtime';
import { ImpactSummary } from '../impact-dashboard/ImpactSummary';
import { HeadcountRow } from './HeadcountRow';
import { PauseControl } from './PauseControl';
import { SiteApiContext, type SiteView } from './siteApi';
import './siteOps.css';

export function useOnline(): boolean {
  const [online, setOnline] = useState(typeof navigator === 'undefined' ? true : navigator.onLine);
  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener('online', on);
    window.addEventListener('offline', off);
    return () => {
      window.removeEventListener('online', on);
      window.removeEventListener('offline', off);
    };
  }, []);
  return online;
}

interface Props {
  siteId: string;
  /** Org Admin acting for a Site: actions are labelled "on behalf of {Site}" (D92). */
  onBehalf?: boolean;
  client?: RealtimeClient;
}

/** Today's Meal Services, Headcount, Need, Pause Offers (spec "Site home"). */
export function SiteHome({ siteId, onBehalf = false, client = realtime }: Props) {
  const { t } = useTranslation();
  const siteApi = useContext(SiteApiContext);
  const online = useOnline();
  // New Offers arrive on the inbox socket; Deliveries change Need: refetch then (D64).
  const load = useCallback(() => siteApi.get(siteId), [siteApi, siteId]);
  const live = useLiveResource<SiteView>({ inbox: true }, load, { client });
  const [saved, setSaved] = useState<SiteView | null>(null);
  useEffect(() => setSaved(null), [live.data]);
  const site = saved ?? live.data;

  if (!site) {
    if (live.error === undefined) return <p className="so-page" aria-busy="true">{t('site.loading')}</p>;
    return (
      <section className="so-page" role="alert">
        <p>{t('site.failed')}</p>
        <button type="button" onClick={() => void live.refresh()}>
          {t('foodSafety.retry')}
        </button>
      </section>
    );
  }
  const label = site.name ?? site.area ?? site.siteId;

  return (
    <section className="so-page">
      <h1>{label}</h1>
      {onBehalf && <p className="so-badge">{t('site.onBehalf', { site: label })}</p>}
      {!online && <p role="status">{t('site.offline')}</p>}
      <PauseControl
        paused={site.paused}
        until={site.offersPausedUntil}
        online={online}
        onChange={async (paused, reason) => setSaved(await siteApi.pause(siteId, paused, reason))}
      />
      <p className={site.pendingOffers > 0 ? 'so-offers so-offers--new' : 'so-offers'}>
        {onBehalf ? (
          t('site.pendingOffers', { count: site.pendingOffers })
        ) : (
          <Link to="/offers">{t('site.pendingOffers', { count: site.pendingOffers })}</Link>
        )}
      </p>
      {site.today.length === 0 ? (
        <p>{t('site.noMealServices')}</p>
      ) : (
        <ul className="so-list">
          {site.today.map((row) => (
            <HeadcountRow
              key={`${row.date}-${row.mealServiceId}-${row.headcount ?? ''}`}
              row={row}
              online={online}
              onSave={async (n) => setSaved(await siteApi.setHeadcount(siteId, row.date, row.mealServiceId, n))}
            />
          ))}
        </ul>
      )}
      <p>
        <Link to={onBehalf ? `/site/${encodeURIComponent(siteId)}/settings` : '/site/settings'}>
          {t('site.settingsLink')}
        </Link>
      </p>
      {!onBehalf && <ImpactSummary />}
    </section>
  );
}
