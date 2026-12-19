import { render, screen, waitFor } from '@testing-library/react';
import { vi } from 'vitest';
import '../../i18n';
import { HotspotMap } from './HotspotMap';
import type { Hotspot } from './impactApi';
import { circle, heightFor } from './mapUtils';

const ml = vi.hoisted(() => {
  const instances: { opts: Record<string, unknown>; easeTo: ReturnType<typeof vi.fn>; layers: unknown[] }[] = [];
  class Map {
    opts: Record<string, unknown>;
    easeTo = vi.fn();
    layers: unknown[] = [];
    handlers: Record<string, () => void> = {};
    constructor(opts: Record<string, unknown>) {
      this.opts = opts;
      instances.push(this);
    }
    on(ev: string, a: unknown, b?: unknown) {
      if (ev === 'load') (a as () => void)();
      void b;
      return this;
    }
    addSource() {}
    addLayer(l: unknown) {
      this.layers.push(l);
    }
    getSource() {
      return { setData: vi.fn() };
    }
    remove() {}
  }
  return { instances, Map, Popup: class {} };
});
vi.mock('maplibre-gl', () => ({ Map: ml.Map, Popup: ml.Popup, default: {} }));

const spots: Hotspot[] = [
  { areaId: 'dwarka', areaName: { en: 'Dwarka', hi: 'द्वारका' }, lat: 28.592, lng: 77.046, radiusMeters: 300, mealsServed: 40 },
  { areaId: 'rohini', areaName: { en: 'Rohini', hi: 'रोहिणी' }, lat: 28.738, lng: 77.082, radiusMeters: 300, mealsServed: 90 },
];

beforeEach(() => ml.instances.splice(0));

test('3D: tilted map with extruded hotspots, eased in, capped zoom', async () => {
  render(<HotspotMap hotspots={spots} webgl reducedMotion={false} />);
  await waitFor(() => expect(ml.instances).toHaveLength(1));
  const map = ml.instances[0]!;
  expect(map.opts.maxZoom).toBe(13);
  expect(map.layers[0]).toMatchObject({ type: 'fill-extrusion' });
  expect(map.easeTo).toHaveBeenCalledWith(expect.objectContaining({ pitch: 55 }));
  expect(screen.getByRole('list', { name: 'Meals served by area' }).textContent).toMatch(/^Rohini: 90 meals/);
});

test('reduced motion: starts tilted, no camera animation (criterion 11)', async () => {
  render(<HotspotMap hotspots={spots} webgl reducedMotion />);
  await waitFor(() => expect(ml.instances).toHaveLength(1));
  expect(ml.instances[0]!.opts.pitch).toBe(55);
  expect(ml.instances[0]!.easeTo).not.toHaveBeenCalled();
});

test('no WebGL: flat 2D circles with area labels', () => {
  render(<HotspotMap hotspots={spots} webgl={false} />);
  const svg = screen.getByRole('img', { name: 'Map of meals served by area' });
  expect(svg.querySelectorAll('circle')).toHaveLength(2);
  expect(screen.getByText('Dwarka', { selector: 'text' })).toBeInTheDocument();
  expect(ml.instances).toHaveLength(0);
});

test('hotspot shapes stay within their radius; heights scale with meals', () => {
  const ring = circle(77.046, 28.592, 300);
  for (const [lng, lat] of ring) {
    const dy = (lat - 28.592) * 111_320;
    const dx = (lng - 77.046) * 111_320 * Math.cos((28.592 * Math.PI) / 180);
    expect(Math.hypot(dx, dy)).toBeLessThan(301);
  }
  expect(heightFor(90, 90)).toBe(1500);
  expect(heightFor(0, 0)).toBe(0);
});
