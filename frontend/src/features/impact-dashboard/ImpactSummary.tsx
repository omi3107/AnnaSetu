import { useCallback, useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { ImpactApiContext } from './impactApi';
import { usePolled } from './usePolled';

/** Small "your impact this week" card for home screens (Org overview, Site home). */
export function ImpactSummary() {
  const { t } = useTranslation();
  const impactApi = useContext(ImpactApiContext);
  const load = useCallback(() => impactApi.me('WEEK'), [impactApi]);
  const { data } = usePolled(load);
  return (
    <section className="so-panel" aria-label={t('impact.summary.title')}>
      <h2>{t('impact.summary.title')}</h2>
      {data ? (
        <p>{t('impact.summary.line', { meals: data.totals.mealsServed, kg: data.totals.estimatedKg })}</p>
      ) : (
        <p aria-busy="true">{t('impact.loading')}</p>
      )}
      <Link to="/impact/me">{t('impact.summary.more')}</Link>
    </section>
  );
}
