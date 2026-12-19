import { useContext, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import 'maplibre-gl/dist/maplibre-gl.css';
import { AuthContext } from '../accounts-roles/AuthContext';
import { formatTime } from '../food-safety/format';
import { ImpactApiContext, type Journey } from './impactApi';
import { hasWebGL, prefersReducedMotion } from './mapUtils';

const STYLE = import.meta.env.VITE_MAP_STYLE_URL ?? 'https://demotiles.maplibre.org/style.json';
const PLAY_MS = 6000;
const TICK_MS = 100;

type Pt = [number, number];
const along = (route: Pt[], f: number): Pt => {
  const [a, b] = [route[0]!, route[route.length - 1]!];
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
};

interface Props {
  journey: Journey;
  onHidden?: () => void;
  webgl?: boolean;
  reducedMotion?: boolean;
}

/** A recent confirmed Delivery replayed from pickup area to Site area, timeline below
 * (D93). Static with prefers-reduced-motion (criterion 11). */
export function JourneyReplay({ journey, onHidden, webgl = hasWebGL(), reducedMotion = prefersReducedMotion() }: Props) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage === 'hi' ? 'hi' : 'en';
  const auth = useContext(AuthContext);
  const impactApi = useContext(ImpactApiContext);
  const [progress, setProgress] = useState(reducedMotion ? 1 : 0);
  const [hiding, setHiding] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<{ getSource(id: string): { setData(d: unknown): void } | undefined; remove(): void } | null>(null);

  useEffect(() => {
    setProgress(reducedMotion ? 1 : 0);
    if (reducedMotion) return;
    const started = Date.now();
    const id = setInterval(() => {
      const f = Math.min(1, (Date.now() - started) / PLAY_MS);
      setProgress(f);
      if (f >= 1) clearInterval(id);
    }, TICK_MS);
    return () => clearInterval(id);
  }, [journey.listingId, reducedMotion]);

  useEffect(() => {
    if (!webgl) return;
    let cancelled = false;
    import('maplibre-gl')
      .then((ml) => {
        if (cancelled || !box.current) return;
        const route = journey.route;
        const m = new ml.Map({ container: box.current, style: STYLE, center: along(route, 0.5), zoom: 10.5, maxZoom: 13, interactive: false });
        m.on('load', () => {
          m.fitBounds([route[0]!, route[route.length - 1]!] as [Pt, Pt], { padding: 50, animate: false });
          m.addSource('route', { type: 'geojson', data: { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: route } } });
          m.addLayer({ id: 'route', type: 'line', source: 'route', paint: { 'line-color': '#84b9f3', 'line-width': 2, 'line-dasharray': [2, 2] } });
          m.addSource('dot', { type: 'geojson', data: dot(route, progress) });
          m.addLayer({ id: 'dot', type: 'circle', source: 'dot', paint: { 'circle-radius': 8, 'circle-color': '#257de0', 'circle-stroke-color': '#fff', 'circle-stroke-width': 2 } });
          map.current = m as unknown as typeof map.current;
        });
      })
      .catch(() => undefined); // no map: the timeline below tells the whole story
    return () => {
      cancelled = true;
      map.current?.remove();
      map.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [webgl, journey.listingId]);

  useEffect(() => {
    map.current?.getSource('dot')?.setData(dot(journey.route, progress));
  }, [progress, journey.route]);

  const lit = Math.max(1, Math.ceil(progress * journey.steps.length));
  const done = progress >= 1;
  const isAdmin = auth?.activeRole?.role === 'PLATFORM_ADMIN';

  return (
    <div className="im-journey">
      {webgl && <div ref={box} className="im-map im-map--journey" role="img" aria-label={t('impact.journey.mapLabel', { from: journey.pickupArea.name[lang], to: journey.siteArea.name[lang] })} />}
      <ol className="im-timeline">
        {journey.steps.map((s, i) => (
          <li key={s.step} className={i < lit ? 'im-step im-step--lit' : 'im-step'} aria-current={i === lit - 1 && !done ? 'step' : undefined}>
            <span className="im-step__time">{formatTime(s.at, lang)}</span> {t(`impact.journey.step.${s.step}`)}
          </li>
        ))}
      </ol>
      {done && (
        <div className="im-journey__done">
          {journey.photoUrl && <img src={journey.photoUrl} alt={t('impact.journey.photoAlt')} className="im-journey__photo" />}
          <p>
            {t('impact.journey.summary', {
              donor: journey.donorType ? t(`donorSignUp.types.${journey.donorType}`, { defaultValue: t('impact.journey.aDonor') }) : t('impact.journey.aDonor'),
              from: journey.pickupArea.name[lang],
              to: journey.siteArea.name[lang],
              plates: journey.plates,
            })}
          </p>
          {journey.timeToPlateMinutes !== null && <p>{t('impact.journey.timeToPlate', { minutes: journey.timeToPlateMinutes })}</p>}
        </div>
      )}
      {isAdmin && (
        <button
          type="button"
          disabled={hiding}
          onClick={async () => {
            setHiding(true);
            try {
              await impactApi.hideJourney(journey.listingId);
              onHidden?.();
            } finally {
              setHiding(false);
            }
          }}
        >
          {t('impact.journey.hide')}
        </button>
      )}
    </div>
  );
}

function dot(route: Pt[], f: number) {
  return { type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: along(route, f) } };
}
