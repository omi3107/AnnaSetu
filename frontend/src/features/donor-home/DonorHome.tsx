import { useCallback, useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { Icon } from '../../design';
import { useAuth } from '../accounts-roles';
import { ImpactApiContext, type ListingOutcome } from '../impact-dashboard/impactApi';
import { usePolled } from '../impact-dashboard/usePolled';
import './donorHome.css';

const ACTIVE = ['OPEN', 'PARTLY_MATCHED', 'MATCHED', 'EXHAUSTED'] as const;
const isActive = (state: string) => (ACTIVE as readonly string[]).includes(state);
const KNOWN = [...ACTIVE, 'COMPLETED', 'CLOSED', 'WITHDRAWN', 'EXPIRED', 'DISCARDED'] as const;
type State = (typeof KNOWN)[number];

/** Donor's feed: what is happening with my food now, then earlier Listings. */
export function DonorHome() {
  const { t, i18n } = useTranslation();
  const { me } = useAuth();
  const api = useContext(ImpactApiContext);
  const load = useCallback(() => api.me('WINTER'), [api]);
  const { data, error, loading, refresh } = usePolled(load);
  const listings = data?.listings ?? [];
  const active = listings.filter((l) => isActive(l.state));
  const earlier = listings.filter((l) => !isActive(l.state));
  const lang = i18n.resolvedLanguage === 'hi' ? 'hi-IN' : 'en-IN';

  const card = (l: ListingOutcome) => (
    <li key={l.listingId}>
      <Link to={`/list/${l.listingId}`} className="donor-card">
        <span className="donor-card__top">
          <strong>{t('donorHome.plates', { count: l.plates })}</strong>
          <span className={isActive(l.state) ? 'chip' : l.served ? 'chip chip--good' : 'chip chip--quiet'}>
            {(KNOWN as readonly string[]).includes(l.state) ? t(`donorHome.state.${l.state as State}`) : l.state}
          </span>
        </span>
        <span className="donor-card__meta">
          {l.confirmedAt &&
            new Date(l.confirmedAt).toLocaleString(lang, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}
          {l.served > 0 && ` · ${t('donorHome.served', { n: l.served })}`}
        </span>
      </Link>
    </li>
  );

  return (
    <section className="donor-home">
      <h1>{t('donorHome.greeting', { name: me?.name ?? '' })}</h1>

      {loading && !data && (
        <div role="status" aria-label={t('donorHome.loading')}>
          <span className="skeleton donor-home__ghost" />
          <span className="skeleton donor-home__ghost" />
        </div>
      )}
      {Boolean(error) && !data && (
        <div className="donor-card" role="alert">
          {t('donorHome.failed')}
          <button type="button" onClick={() => void refresh()}>
            {t('foodSafety.retry')}
          </button>
        </div>
      )}
      {data && (
        <>
          {data.totals.mealsServed > 0 && (
            <Link to="/impact/me" className="donor-impact">
              <strong>{data.totals.mealsServed.toLocaleString(lang)}</strong>
              <span>{t('donorHome.impact')}</span>
            </Link>
          )}
          {listings.length === 0 ? (
            <div className="donor-empty">
              <span className="donor-empty__art">
                <Icon name="mic" />
              </span>
              <p>{t('donorHome.empty')}</p>
            </div>
          ) : (
            <>
              <h2>{t('donorHome.active')}</h2>
              {active.length === 0 ? <p className="donor-card__meta">{t('donorHome.nothing')}</p> : <ul>{active.map(card)}</ul>}
              {earlier.length > 0 && (
                <>
                  <h2>{t('donorHome.earlier')}</h2>
                  <ul>{earlier.map(card)}</ul>
                </>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
