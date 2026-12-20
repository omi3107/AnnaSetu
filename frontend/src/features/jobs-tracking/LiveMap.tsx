import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import 'maplibre-gl/dist/maplibre-gl.css';
import { loadMaplibre } from '../../lib/maplibre';

const STYLE = import.meta.env.VITE_MAP_STYLE_URL ?? 'https://demotiles.maplibre.org/style.json';

export interface MapPoint {
  id: string;
  lat: number;
  lng: number;
  label: string;
}

interface MarkerLike {
  setLngLat(p: [number, number]): MarkerLike;
  addTo(m: unknown): MarkerLike;
  remove(): void;
}

/** Live map of Volunteers / places (MapLibre, loaded lazily). Markers follow `points`. */
export function LiveMap({ points }: { points: MapPoint[] }) {
  const { t } = useTranslation();
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<{ remove(): void; setCenter(c: [number, number]): void } | null>(null);
  const markers = useRef(new Map<string, MarkerLike>());
  const makeMarker = useRef<((label: string) => MarkerLike) | null>(null);
  const latest = useRef(points);
  latest.current = points;

  function sync() {
    const make = makeMarker.current;
    const m = map.current;
    if (!make || !m) return;
    const seen = new Set<string>();
    for (const p of latest.current) {
      seen.add(p.id);
      const existing = markers.current.get(p.id);
      if (existing) existing.setLngLat([p.lng, p.lat]);
      else markers.current.set(p.id, make(p.label).setLngLat([p.lng, p.lat]).addTo(m));
    }
    for (const [id, mk] of markers.current) {
      if (!seen.has(id)) {
        mk.remove();
        markers.current.delete(id);
      }
    }
  }

  useEffect(() => {
    let cancelled = false;
    const first = latest.current[0];
    loadMaplibre()
      .then(({ Map: MlMap, Marker }) => {
        if (cancelled || !box.current) return;
        map.current = new MlMap({
          container: box.current,
          style: STYLE,
          center: first ? [first.lng, first.lat] : [77.209, 28.6139],
          zoom: 13,
        });
        makeMarker.current = (label) => {
          const el = document.createElement('div');
          el.className = 'jt-marker';
          el.textContent = label;
          return new Marker({ element: el }) as unknown as MarkerLike;
        };
        sync();
      })
      .catch(() => undefined); // no WebGL: the list below the map still shows everything
    const current = markers.current;
    return () => {
      cancelled = true;
      current.forEach((m) => m.remove());
      current.clear();
      map.current?.remove();
      map.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(sync, [points]);

  return <div ref={box} className="jt-map" role="application" aria-label={t('jobs.mapLabel')} />;
}
