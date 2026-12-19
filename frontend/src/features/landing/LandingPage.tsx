import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Compass,
  HandHeart,
  HeartHandshake,
  Mic,
  Route,
  Scale,
  ShieldCheck,
  Snowflake,
  Truck,
  UtensilsCrossed,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useServices } from '../../app/providers/AppProviders';
import { ErrorBanner, LoadingState } from '../../components/common';
import { StatTile } from '../../components/layout';
import { Card, CardHeader, StatusBadge, VerdictBadge } from '../../components/ui';
import type { ImpactSummary } from '../../types';
import { AnnaSetuMascot } from './AnnaSetuMascot';
import { PixelSnowCanvas } from './PixelSnowCanvas';
import './landing.css';

export function LandingPage() {
  const { t } = useTranslation();
  const services = useServices();
  const [impact, setImpact] = useState<ImpactSummary | null>(null);
  const [loadingImpact, setLoadingImpact] = useState(true);
  const [impactError, setImpactError] = useState<unknown>(null);

  const loadImpact = useCallback(async (signal?: AbortSignal) => {
    setLoadingImpact(true);
    setImpactError(null);
    try {
      const summary = await services.impact.getPublicSummary({ city: 'delhi', period: 'WINTER' }, signal);
      setImpact(summary);
    } catch (err) {
      if (!(err instanceof DOMException && err.name === 'AbortError')) {
        setImpactError(err);
      }
    } finally {
      setLoadingImpact(false);
    }
  }, [services]);

  useEffect(() => {
    const controller = new AbortController();
    void loadImpact(controller.signal);
    return () => controller.abort();
  }, [loadImpact]);

  const workflowSteps = [
    {
      num: '01',
      icon: <Mic size={22} aria-hidden="true" />,
      title: t('landing.howItWorks.step1Title'),
      body: t('landing.howItWorks.step1Body'),
    },
    {
      num: '02',
      icon: <ShieldCheck size={22} aria-hidden="true" />,
      title: t('landing.howItWorks.step2Title'),
      body: t('landing.howItWorks.step2Body'),
    },
    {
      num: '03',
      icon: <Route size={22} aria-hidden="true" />,
      title: t('landing.howItWorks.step3Title'),
      body: t('landing.howItWorks.step3Body'),
    },
    {
      num: '04',
      icon: <Truck size={22} aria-hidden="true" />,
      title: t('landing.howItWorks.step4Title'),
      body: t('landing.howItWorks.step4Body'),
    },
  ];

  const roleCards = [
    {
      icon: <UtensilsCrossed size={20} aria-hidden="true" />,
      title: t('landing.roles.donorTitle'),
      body: t('landing.roles.donorBody'),
      cta: t('landing.roles.donorCta'),
      to: '/list',
    },
    {
      icon: <Building2 size={20} aria-hidden="true" />,
      title: t('landing.roles.siteTitle'),
      body: t('landing.roles.siteBody'),
      cta: t('landing.roles.siteCta'),
      to: '/offers',
    },
    {
      icon: <HeartHandshake size={20} aria-hidden="true" />,
      title: t('landing.roles.volunteerTitle'),
      body: t('landing.roles.volunteerBody'),
      cta: t('landing.roles.volunteerCta'),
      to: '/jobs',
    },
    {
      icon: <Compass size={20} aria-hidden="true" />,
      title: t('landing.roles.orgAdminTitle'),
      body: t('landing.roles.orgAdminBody'),
      cta: t('landing.roles.orgAdminCta'),
      to: '/site',
    },
  ];

  const testimonials = [
    {
      quote: t('landing.testimonials.item1Quote'),
      author: t('landing.testimonials.item1Author'),
      role: t('landing.testimonials.item1Role'),
    },
    {
      quote: t('landing.testimonials.item2Quote'),
      author: t('landing.testimonials.item2Author'),
      role: t('landing.testimonials.item2Role'),
    },
    {
      quote: t('landing.testimonials.item3Quote'),
      author: t('landing.testimonials.item3Author'),
      role: t('landing.testimonials.item3Role'),
    },
  ];

  return (
    <div className="landing">
      {/* D57: Winter styling appears ONLY on this initial hero section */}
      <section className="landing-hero" aria-labelledby="landing-hero-title">
        <PixelSnowCanvas />
        <div className="landing-hero__content">
          <div>
            <span className="landing-hero__pill">
              <Snowflake size={14} aria-hidden="true" />
              <span>{t('landing.hero.badge')}</span>
            </span>
            <h1 id="landing-hero-title" className="landing-hero__title">
              {t('landing.hero.headline')}
            </h1>
            <p className="landing-hero__subtitle">{t('landing.hero.description')}</p>
            <div className="landing-hero__actions">
              <Link to="/list" className="as-btn as-btn--lg landing-hero__cta-primary">
                <span>{t('landing.hero.ctaDonate')}</span>
                <ArrowRight size={18} aria-hidden="true" />
              </Link>
              <Link to="/jobs" className="as-btn as-btn--lg landing-hero__cta-ghost">
                {t('landing.hero.ctaVolunteer')}
              </Link>
              <Link to="/impact" className="as-btn as-btn--lg landing-hero__cta-ghost">
                {t('landing.hero.ctaImpact')}
              </Link>
              <Link to="/account" className="as-btn as-btn--lg landing-hero__cta-ghost">
                {t('landing.hero.ctaGetStarted')}
              </Link>
            </div>
          </div>

          <aside className="landing-hero__card" aria-label={t('landing.hero.mascotLabel')}>
            <AnnaSetuMascot className="landing-hero__mascot" />
            <VerdictBadge verdict="SAFE" />
            <strong>{t('landing.hero.cardTitle')}</strong>
            <p className="landing-hero__card-note">{t('landing.hero.cardBody')}</p>
          </aside>
        </div>

        {/* Pixel snow drifts along the bottom edge of the winter hero (D57) */}
        <svg
          className="landing-hero__drifts"
          viewBox="0 0 1200 60"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path
            d="M0 44 L80 44 L80 34 L200 34 L200 26 L360 26 L360 38 L520 38 L520 22 L700 22 L700 34 L860 34 L860 24 L1040 24 L1040 36 L1200 36 L1200 60 L0 60 Z"
            fill="#FAF7F0"
          />
          <path
            d="M0 50 L140 50 L140 42 L310 42 L310 48 L480 48 L480 38 L660 38 L660 46 L900 46 L900 38 L1080 38 L1080 48 L1200 48 L1200 60 L0 60 Z"
            fill="#FFFFFF"
            opacity="0.7"
          />
        </svg>
      </section>

      {/* How AnnaSetu Works */}
      <section className="landing-section" aria-labelledby="how-it-works-title">
        <div className="landing-section__header">
          <div>
            <span className="landing-section__eyebrow">{t('landing.howItWorks.eyebrow')}</span>
            <h2 id="how-it-works-title">{t('landing.howItWorks.title')}</h2>
            <p className="landing-section__lead">{t('landing.howItWorks.subtitle')}</p>
          </div>
        </div>
        <div className="landing-steps-grid">
          {workflowSteps.map((step) => (
            <Card key={step.num} interactive>
              <div className="landing-step__icon">{step.icon}</div>
              <div className="landing-step__num">{step.num}</div>
              <h3>{step.title}</h3>
              <p className="landing-section__lead">{step.body}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* Demo Impact Statistics */}
      <section className="landing-section" aria-labelledby="demo-impact-title">
        <div className="landing-section__header">
          <div>
            <span className="landing-section__eyebrow">{t('landing.impact.eyebrow')}</span>
            <h2 id="demo-impact-title">{t('landing.impact.title')}</h2>
            <p className="landing-section__lead">{t('landing.impact.subtitle')}</p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--as-space-sm)', flexWrap: 'wrap' }}>
            <StatusBadge tone="caution">{t('landing.impact.demoBadge')}</StatusBadge>
            <Link to="/impact" className="as-btn as-btn--secondary">
              <span>{t('landing.impact.exploreLink')}</span>
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>
        </div>

        {impactError ? <ErrorBanner error={impactError} onRetry={() => void loadImpact()} /> : null}
        {loadingImpact ? (
          <LoadingState count={3} />
        ) : (
          impact && (
            <div className="as-grid">
              <StatTile
                label={t('landing.impact.mealsServedLabel')}
                value={impact.mealsServed.toLocaleString()}
                hint={t('landing.impact.mealsServedHint')}
                icon={<HandHeart size={16} aria-hidden="true" />}
              />
              <StatTile
                label={t('landing.impact.estimatedKgLabel')}
                value={`${impact.estimatedKg.toLocaleString()} kg`}
                hint={t('landing.impact.estimatedKgHint')}
                icon={<Scale size={16} aria-hidden="true" />}
              />
              <StatTile
                label={t('landing.impact.safeTimeLabel')}
                value={`${impact.percentWithinSafeTime}%`}
                hint={t('landing.impact.safeTimeHint')}
                icon={<CheckCircle2 size={16} aria-hidden="true" />}
              />
            </div>
          )
        )}
      </section>

      {/* Why AnnaSetu & Role Introduction */}
      <section className="landing-section" aria-labelledby="roles-title">
        <div className="landing-section__header">
          <div>
            <span className="landing-section__eyebrow">{t('landing.roles.eyebrow')}</span>
            <h2 id="roles-title">{t('landing.roles.title')}</h2>
            <p className="landing-section__lead">{t('landing.roles.subtitle')}</p>
          </div>
        </div>
        <div className="landing-roles-grid">
          {roleCards.map((role) => (
            <Card key={role.title} interactive>
              <CardHeader title={role.title} action={<span className="landing-step__icon">{role.icon}</span>} />
              <p className="landing-section__lead" style={{ marginBottom: 'var(--as-space-md)' }}>
                {role.body}
              </p>
              <Link to={role.to} className="as-btn as-btn--outline">
                <span>{role.cta}</span>
                <ArrowRight size={15} aria-hidden="true" />
              </Link>
            </Card>
          ))}
        </div>
      </section>

      {/* Clearly Labelled Sample Stories */}
      <section className="landing-section" aria-labelledby="stories-title">
        <div className="landing-section__header">
          <div>
            <span className="landing-section__eyebrow">{t('landing.testimonials.eyebrow')}</span>
            <h2 id="stories-title">{t('landing.testimonials.title')}</h2>
          </div>
          <StatusBadge tone="neutral">{t('landing.testimonials.sampleBadge')}</StatusBadge>
        </div>
        <div className="landing-testimonials">
          {testimonials.map((item) => (
            <Card key={item.author}>
              <StatusBadge tone="primary">{item.role}</StatusBadge>
              <blockquote className="landing-quote">“{item.quote}”</blockquote>
              <div className="landing-quote__author">{item.author}</div>
            </Card>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="landing-footer" aria-label={t('landing.footer.ariaLabel')}>
        <div>
          <strong style={{ color: 'var(--as-color-primary)', fontSize: 'var(--as-font-size-lg)' }}>
            {t('app.name')}
          </strong>
          <p style={{ marginTop: 'var(--as-space-xs)' }}>{t('landing.footer.projectSummary')}</p>
          <p style={{ fontSize: 'var(--as-font-size-xs)' }}>{t('landing.footer.dataAttribution')}</p>
        </div>

        <div className="landing-footer__links">
          <strong style={{ color: 'var(--as-color-on-surface)' }}>{t('landing.footer.platformHeading')}</strong>
          <Link to="/list">{t('nav.speakToList')}</Link>
          <Link to="/offers">{t('nav.offers')}</Link>
          <Link to="/jobs">{t('nav.jobs')}</Link>
          <Link to="/site">{t('nav.site')}</Link>
        </div>

        <div className="landing-footer__links">
          <strong style={{ color: 'var(--as-color-on-surface)' }}>{t('landing.footer.resourcesHeading')}</strong>
          <Link to="/impact">{t('nav.impact')}</Link>
          <Link to="/notifications">{t('nav.notifications')}</Link>
          <Link to="/account">{t('nav.account')}</Link>
        </div>
      </footer>
    </div>
  );
}
