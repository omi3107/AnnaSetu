import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import 'maplibre-gl/dist/maplibre-gl.css';
import { loadMaplibre } from '../../lib/maplibre';

/** Map style: Amazon Location style URL once deployed (`VITE_MAP_STYLE_URL`); a free demo style locally. */
const STYLE = import.meta.env.VITE_MAP_STYLE_URL ?? 'https://demotiles.maplibre.org/style.json';

interface Props {
  lat: number;
  lng: number;
  onMove(lat: number, lng: number): void;
}

/** Draggable pickup pin (spec "Address"). MapLibre loads lazily: only on this step. */
export function PinMap({ lat, lng, onMove }: Props) {
  const { t } = useTranslation();
  const box = useRef<HTMLDivElement>(null);
  const marker = useRef<{ setLngLat(p: [number, number]): unknown } | null>(null);
  const moved = useRef(onMove);
  moved.current = onMove;

  useEffect(() => {
    let map: { remove(): void } | null = null;
    let cancelled = false;
    void loadMaplibre().then(({ Map, Marker }) => {
      if (cancelled || !box.current) return;
      const m = new Map({ container: box.current, style: STYLE, center: [lng, lat], zoom: 15 });
      const pin = new Marker({ draggable: true }).setLngLat([lng, lat]).addTo(m);
      pin.on('dragend', () => {
        const p = pin.getLngLat();
        moved.current(p.lat, p.lng);
      });
      map = m;
      marker.current = pin;
    });
    return () => {
      cancelled = true;
      map?.remove();
      marker.current = null;
    };
    // Map is made once; later coords move the pin below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    marker.current?.setLngLat([lng, lat]);
  }, [lat, lng]);

  return <div ref={box} className="auth-map" role="application" aria-label={t('donorSignUp.dragPin')} />;
}
