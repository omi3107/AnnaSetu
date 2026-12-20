import { useCallback, useContext } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { Icon, type IconName, WinterHero } from '../../design';
import { LanguageSwitch } from '../../i18n/LanguageSwitch';
import { ImpactApiContext } from '../impact-dashboard/impactApi';
import { usePolled } from '../impact-dashboard/usePolled';
import './landing.css';

const STEPS = ['speak', 'check', 'deliver'] as const;
const ROLES: { key: 'donor' | 'site' | 'volunteer'; icon: IconName }[] = [
  { key: 'donor', icon: 'plus' },
  { key: 'site', icon: 'site' },
  { key: 'volunteer', icon: 'jobs' },
];

/** Public home for signed-out visitors: what AnnaSetu does, live proof, two doors. */
export function LandingPage() {
  const { t, i18n } = useTranslation();
  const api = useContext(ImpactApiContext);
  const load = useCallback(() => api.tiles('WINTER'), [api]);
  const { data, error, loading } = usePolled(load);
  const meals = data?.tiles.mealsServed;
  const pct = data?.tiles.pctWithinSafeTime;

  return (
    <main className="landing">
      <WinterHero className="landing__hero" actions={<LanguageSwitch />}>
        <p className="landing__brand">
          <img src="/icons/icon.svg" alt="" width="32" height="32" />
          {t('app.name')}
        </p>
        <h1>{t('landing.headline')}</h1>
        {!(error && !data) && (
          <div className="landing__stat">
            {loading && !data ? (
              <span className="landing__skeleton" role="status" aria-label={t('impact.loading')} />
            ) : meals ? (
              <>
                <strong>{meals.toLocaleString(i18n.resolvedLanguage === 'hi' ? 'hi-IN' : 'en-IN')}</strong>
                <span>{t('landing.meals')}</span>
              </>
            ) : (
              <span>{t('landing.starting')}</span>
            )}
          </div>
        )}
        <div className="landing__ctas">
          <Link to="/sign-in" className="cta cta--main">{t('auth.signIn')}</Link>
          <Link to="/impact" className="cta">{t('landing.seeImpact')}</Link>
        </div>
      </WinterHero>

      <section className="landing__section">
        <h2>{t('landing.how')}</h2>
        <ol className="landing__steps">
          {STEPS.map((s, i) => (
            <li key={s}>
              <span className="landing__num">{i + 1}</span>
              <div>
                <h3>{t(`landing.steps.${s}.title`)}</h3>
                <p>{t(`landing.steps.${s}.body`)}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="landing__section">
        <h2>{t('landing.who')}</h2>
        <ul className="landing__roles">
          {ROLES.map((r) => (
            <li key={r.key}>
              <Link to="/sign-in">
                <Icon name={r.icon} />
                <span>{t(`landing.roles.${r.key}`)}</span>
              </Link>
            </li>
          ))}
        </ul>
        {pct !== null && pct !== undefined && (
          <p className="landing__safe">
            <strong>{Math.round(pct)}%</strong> {t('landing.safe')}
          </p>
        )}
        <Link to="/impact" className="landing__footer">{t('auth.publicDashboard')}</Link>
      </section>
    </main>
  );
}
