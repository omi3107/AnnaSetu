import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import 'maplibre-gl/dist/maplibre-gl.css';
import { loadMaplibre } from '../../lib/maplibre';
import type { Hotspot } from './impactApi';
import { circle, hasWebGL, heightFor, prefersReducedMotion } from './mapUtils';

const STYLE = import.meta.env.VITE_MAP_STYLE_URL ?? 'https://demotiles.maplibre.org/style.json';
const DELHI: [number, number] = [77.15, 28.63];
const MAX_ZOOM = 13; // hotspots stay area-level however far you zoom
const PITCH = 55;

interface Props {
  hotspots: Hotspot[];
  /** Journey replay draws on the same map (impact-dashboard 05). */
  onMap?: (map: unknown, ml: unknown, reducedMotion: boolean) => void | (() => void);
  webgl?: boolean;
  reducedMotion?: boolean;
}

function geojson(hotspots: Hotspot[]) {
  const max = Math.max(0, ...hotspots.map((h) => h.mealsServed));
  return {
    type: 'FeatureCollection' as const,
    features: hotspots.map((h) => ({
      type: 'Feature' as const,
      properties: { areaId: h.areaId, meals: h.mealsServed, height: heightFor(h.mealsServed, max) },
      geometry: { type: 'Polygon' as const, coordinates: [circle(h.lng, h.lat, h.radiusMeters)] },
    })),
  };
}

/** Tilted 3D map of Meals Served hotspots per area (D93). 2D circles without WebGL;
 * no camera or extrusion animation with prefers-reduced-motion (criterion 11). */
export function HotspotMap({ hotspots, onMap, webgl = hasWebGL(), reducedMotion = prefersReducedMotion() }: Props) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage === 'hi' ? 'hi' : 'en';
  const box = useRef<HTMLDivElement>(null);
  const latest = useRef(hotspots);
  latest.current = hotspots;
  const mapRef = useRef<{ getSource(id: string): { setData(d: unknown): void } | undefined } | null>(null);

  useEffect(() => {
    if (!webgl) return;
    let cancelled = false;
    let map: { remove(): void } | null = null;
    let cleanup: void | (() => void);
    loadMaplibre()
      .then((ml) => {
        if (cancelled || !box.current) return;
        const m = new ml.Map({
          container: box.current,
          style: STYLE,
          center: DELHI,
          zoom: 10.3,
          maxZoom: MAX_ZOOM,
          pitch: reducedMotion ? PITCH : 0,
          bearing: reducedMotion ? -15 : 0,
          attributionControl: { compact: true },
        });
        map = m;
        m.on('load', () => {
          m.addSource('hotspots', { type: 'geojson', data: geojson(latest.current) });
          m.addLayer({
            id: 'hotspots',
            type: 'fill-extrusion',
            source: 'hotspots',
            paint: {
              'fill-extrusion-color': ['interpolate', ['linear'], ['get', 'height'], 150, '#a3bcab', 1500, '#2f4a3a'],
              'fill-extrusion-height': ['get', 'height'],
              'fill-extrusion-opacity': 0.9,
            },
          });
          type Click = { features?: { properties: { areaId: string } }[]; lngLat: [number, number] };
          const onLayer = m as unknown as { on(ev: 'click', layer: string, fn: (e: Click) => void): void };
          onLayer.on('click', 'hotspots', (e) => {
            const f = e.features?.[0];
            const h = f && latest.current.find((x) => x.areaId === f.properties.areaId);
            if (!h) return;
            new ml.Popup({ closeButton: false })
              .setLngLat(e.lngLat)
              .setText(t('impact.map.areaTotal', { area: h.areaName[lang], n: h.mealsServed }))
              .addTo(m);
          });
          if (!reducedMotion) m.easeTo({ pitch: PITCH, bearing: -15, duration: 2000 });
          mapRef.current = m as unknown as typeof mapRef.current;
          cleanup = onMap?.(m, ml, reducedMotion);
        });
      })
      .catch(() => undefined); // map failed: the list below still shows every area
    return () => {
      cancelled = true;
      if (typeof cleanup === 'function') cleanup();
      map?.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [webgl, reducedMotion]);

  useEffect(() => {
    mapRef.current?.getSource('hotspots')?.setData(geojson(hotspots));
  }, [hotspots]);

  return (
    <>
      {webgl ? (
        <div ref={box} className="im-map" role="application" aria-label={t('impact.map.label')} />
      ) : (
        <FlatMap hotspots={hotspots} lang={lang} />
      )}
      <ul className="im-area-list" aria-label={t('impact.map.listLabel')}>
        {[...hotspots]
          .sort((a, b) => b.mealsServed - a.mealsServed)
          .map((h) => (
            <li key={h.areaId}>{t('impact.map.areaTotal', { area: h.areaName[lang], n: h.mealsServed })}</li>
          ))}
      </ul>
    </>
  );
}

/** No-WebGL fallback: circles sized by Meals Served on a plain Delhi frame. */
function FlatMap({ hotspots, lang }: { hotspots: Hotspot[]; lang: 'en' | 'hi' }) {
  const { t } = useTranslation();
  const [w, e, s, n] = [76.95, 77.35, 28.45, 28.8];
  const max = Math.max(1, ...hotspots.map((h) => h.mealsServed));
  return (
    <svg className="im-map im-map--flat" viewBox="0 0 400 350" role="img" aria-label={t('impact.map.label')}>
      <rect width="400" height="350" fill="#f1efea" />
      {hotspots.map((h) => {
        const x = ((h.lng - w) / (e - w)) * 400;
        const y = ((n - h.lat) / (n - s)) * 350;
        return (
          <g key={h.areaId}>
            <circle cx={x} cy={y} r={6 + 18 * Math.sqrt(h.mealsServed / max)} fill="#557662" fillOpacity={0.75} stroke="#fff" strokeWidth={2}>
              <title>{t('impact.map.areaTotal', { area: h.areaName[lang], n: h.mealsServed })}</title>
            </circle>
            <text x={x} y={y - 26} textAnchor="middle" fontSize="11" fill="#2c2e2d">
              {h.areaName[lang]}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
