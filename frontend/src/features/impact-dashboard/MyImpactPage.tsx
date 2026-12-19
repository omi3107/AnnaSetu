import { useCallback, useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { formatTime } from '../food-safety/format';
import { HungerGapChart } from './charts';
import { ImpactApiContext, type MyImpact, type Period } from './impactApi';
import { ImpactTiles } from './ImpactTiles';
import { PeriodChips } from './PeriodChips';
import { SafetyMetrics } from './SafetyMetrics';
import { usePolled } from './usePolled';
import './impact.css';

/** Own impact for the active role (spec "Role views"; D27, criterion 9). */
export function MyImpactPage() {
  const { t } = useTranslation();
  const impactApi = useContext(ImpactApiContext);
  const [period, setPeriod] = useState<Period>('WEEK');
  const load = useCallback(() => impactApi.me(period), [impactApi, period]);
  const me = usePolled(load);
  const data = me.data;
  return (
    <section className="im-page">
      <h1>{t('impact.me.title')}</h1>
      <PeriodChips period={period} onChange={setPeriod} />
      {me.error !== undefined && (
        <div className="im-error" role="alert">
          <p>{t('impact.failed')}</p>
          <button type="button" onClick={() => void me.refresh()}>
            {t('foodSafety.retry')}
          </button>
        </div>
      )}
      {!data ? (
        me.error === undefined && <p aria-busy="true">{t('impact.loading')}</p>
      ) : (
        <>
          {data.totals.mealsServed === 0 && data.totals.platesListed === 0 && <p className="im-empty">{t('impact.me.empty')}</p>}
          <ImpactTiles tiles={data.totals} />
          {data.role === 'DONOR' && <DonorOutcomes data={data} />}
          {data.role === 'ORG_ADMIN' && <OrgSites data={data} />}
          {data.role === 'PLATFORM_ADMIN' && (
            <>
              <section className="im-section">
                <h2>{t('impact.me.fairness')}</h2>
                <p className="im-means">{t('impact.me.fairnessMeans')}</p>
                {data.fairness?.length ? <HungerGapChart rows={data.fairness} /> : <p>{t('impact.hungerGap.empty')}</p>}
              </section>
              <SafetyMetrics period={period} />
              <Link to="/impact">{t('impact.me.publicLink')}</Link>
            </>
          )}
        </>
      )}
    </section>
  );
}

function DonorOutcomes({ data }: { data: MyImpact }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const listings = data.listings ?? [];
  return (
    <section className="im-section">
      <h2>{t('impact.me.listings')}</h2>
      {listings.length === 0 ? (
        <p>{t('impact.me.empty')}</p>
      ) : (
        <ul className="im-outcomes">
          {listings.map((l) => (
            <li key={l.listingId} aria-label={t('impact.me.listingLabel', { ref: l.listingId.slice(-6) })}>
              <strong>
                {l.confirmedAt ? formatTime(l.confirmedAt, lang) : '—'} · {t('impact.plates', { n: l.plates })}
              </strong>
              <span>
                {t('impact.me.outcome', { delivered: l.delivered, served: l.served, notRecorded: l.notRecorded, discarded: l.discarded })}
              </span>
              {l.reasons.length > 0 && <span className="im-muted">{t('impact.me.reasons', { reasons: l.reasons.join(', ') })}</span>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function OrgSites({ data }: { data: MyImpact }) {
  const { t } = useTranslation();
  return (
    <>
      <section className="im-section">
        <h2>{t('impact.me.sites')}</h2>
        <table className="so-table">
          <thead>
            <tr>
              <th scope="col">{t('impact.me.site')}</th>
              <th scope="col">{t('impact.tiles.meals')}</th>
              <th scope="col">{t('impact.me.headcountVsReceived')}</th>
            </tr>
          </thead>
          <tbody>
            {(data.sites ?? []).map((s) => (
              <tr key={s.siteId}>
                <th scope="row">{s.name ?? s.area ?? s.siteId}</th>
                <td>
                  {s.mealsServed}
                  {s.mealServices.length > 0 && <span className="im-muted"> ({s.mealServices.map((m) => `${m.name} ${m.mealsServed}`).join(' · ')})</span>}
                </td>
                <td>
                  {s.platesReceived} / {s.headcount}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {(data.trend ?? []).length > 0 && (
        <section className="im-section">
          <h2>{t('impact.me.trend')}</h2>
          <table className="so-table">
            <tbody>
              {data.trend!.map((d) => (
                <tr key={d.date}>
                  <th scope="row">{d.date}</th>
                  <td>{t('impact.me.trendRow', { received: d.platesReceived, headcount: d.headcount })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </>
  );
}
