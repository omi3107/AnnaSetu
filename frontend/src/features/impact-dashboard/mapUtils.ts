/** Map helpers for the public impact map (D27, D93): area-level shapes only. */

const M_PER_DEG = 111_320;

/** A circle polygon (GeoJSON ring, [lng, lat]) of `radiusM` around a point. */
export function circle(lng: number, lat: number, radiusM: number, sides = 32): [number, number][] {
  const ring: [number, number][] = [];
  const dLat = radiusM / M_PER_DEG;
  const dLng = radiusM / (M_PER_DEG * Math.cos((lat * Math.PI) / 180));
  for (let i = 0; i <= sides; i++) {
    const a = (2 * Math.PI * i) / sides;
    ring.push([+(lng + dLng * Math.sin(a)).toFixed(6), +(lat + dLat * Math.cos(a)).toFixed(6)]);
  }
  return ring;
}

/** Extrusion height in metres: visible for small counts, capped for big ones. */
export function heightFor(meals: number, max: number): number {
  if (max <= 0) return 0;
  return Math.round(150 + 1350 * Math.min(1, meals / max));
}

export function hasWebGL(): boolean {
  try {
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl'));
  } catch {
    return false;
  }
}

export function prefersReducedMotion(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
