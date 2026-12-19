import { useCallback, useContext, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { LanguageSwitch } from '../../i18n/LanguageSwitch';
import { formatTime } from '../food-safety/format';
import { ImpactApiContext, type Period, PERIODS } from './impactApi';
import { FestiveCalendar, FunnelChart, HungerGapChart } from './charts';
import { HotspotMap } from './HotspotMap';
import { ImpactTiles } from './ImpactTiles';
import { JourneyReplay } from './JourneyReplay';
import { ViewSection } from './ViewSection';
import { usePolled } from './usePolled';
import './impact.css';

const STALE_MS = 2 * 60_000;

/** Public impact dashboard, no sign-in (spec "Public dashboard"; D50–D53, D93). */
export function ImpactDashboardPage({ now = () => Date.now() }: { now?: () => number }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage ?? 'en';
  const impactApi = useContext(ImpactApiContext);
  const [period, setPeriod] = useState<Period>('TODAY');
  const load = useCallback(() => impactApi.tiles(period), [impactApi, period]);
  const tiles = usePolled(load);
  const data = tiles.data;
  const stale = data && now() - new Date(data.updatedAt).getTime() > STALE_MS;

  return (
    <section className="im-page">
      <header className="im-hero">
        <div>
          <h1>{t('impact.heading')}</h1>
          <p>{t('impact.subheading')}</p>
        </div>
        <LanguageSwitch />
      </header>
      <div className="im-chips" role="group" aria-label={t('impact.periodLabel')}>
        {PERIODS.map((p) => (
          <button key={p} type="button" aria-pressed={p === period} onClick={() => setPeriod(p)}>
            {t(`impact.period.${p}`)}
          </button>
        ))}
      </div>
      {tiles.error !== undefined && (
        <div className="im-error" role="alert">
          <p>{t('impact.failed')}</p>
          <button type="button" onClick={() => void tiles.refresh()}>
            {t('foodSafety.retry')}
          </button>
        </div>
      )}
      {!data ? (
        tiles.error === undefined && (
          <ul className="im-tiles" aria-busy="true" aria-label={t('impact.loading')}>
            {[0, 1, 2].map((i) => (
              <li key={i} className="im-tile im-skeleton" />
            ))}
          </ul>
        )
      ) : (
        <>
          {data.tiles.mealsServed === 0 && (
            <div className="im-empty">
              <p>{t(`impact.empty.${period}`)}</p>
              {period !== 'WINTER' && (
                <button type="button" onClick={() => setPeriod('WINTER')}>
                  {t('impact.showWinter')}
                </button>
              )}
            </div>
          )}
          <ImpactTiles tiles={data.tiles} />
          {stale && <p className="im-muted">{t('impact.updated', { time: formatTime(data.updatedAt, lang) })}</p>}
        </>
      )}
      <div className="im-views">
        <ViewSection
          name="live-map"
          period={period}
          wide
          title={t('impact.map.title')}
          means={t('impact.map.means')}
          isEmpty={(d) => d.hotspots.length === 0}
          empty={t('impact.map.empty')}
        >
          {(d) => <HotspotMap hotspots={d.hotspots} />}
        </ViewSection>
        <ViewSection
          name="meal-journey"
          period={period}
          wide
          title={t('impact.journey.title')}
          means={t('impact.journey.means')}
          isEmpty={(d) => d.journey === null}
          empty={t('impact.journey.empty')}
        >
          {(d, refresh) => d.journey && <JourneyReplay journey={d.journey} onHidden={() => void refresh()} />}
        </ViewSection>
        <ViewSection
          name="hunger-gap"
          period={period}
          title={t('impact.hungerGap.title')}
          means={t('impact.hungerGap.means')}
          isEmpty={(d) => d.rows.length === 0}
          empty={t('impact.hungerGap.empty')}
        >
          {(d) => <HungerGapChart rows={d.rows} />}
        </ViewSection>
        <ViewSection
          name="funnel"
          period={period}
          title={t('impact.funnel.title')}
          means={t('impact.funnel.means')}
          isEmpty={(d) => d.funnel.listed + d.funnel.delivered + d.funnel.discarded === 0}
          empty={t('impact.funnel.empty')}
        >
          {(d) => <FunnelChart funnel={d.funnel} />}
        </ViewSection>
        <ViewSection
          name="festive-calendar"
          period={period}
          wide
          title={t('impact.calendar.title')}
          means={t('impact.calendar.means')}
          isEmpty={(d) => d.days.every((x) => x.mealsServed === 0)}
          empty={t('impact.calendar.empty')}
        >
          {(d) => <FestiveCalendar days={d.days} />}
        </ViewSection>
      </div>
    </section>
  );
}
