import { vi } from 'vitest';
import type { SiteApi, SiteView } from '../features/site-ops/siteApi';

export function siteView(over: Partial<SiteView> = {}): SiteView {
  return {
    siteId: 'S1',
    orgId: 'O1',
    name: 'Seelampur Site 1',
    sensitive: false,
    capacity: 100,
    diets: ['VEG', 'NON_VEG'],
    canReheat: false,
    storagePlates: 0,
    mealServices: [{ mealServiceId: 'ms-dinner', name: 'Dinner', start: '19:00', end: '01:00' }],
    paused: false,
    offersPausedUntil: null,
    pauseReason: null,
    pendingOffers: 2,
    today: [
      {
        mealServiceId: 'ms-dinner',
        name: 'Dinner',
        start: '19:00',
        end: '01:00',
        date: '2026-12-18',
        headcount: 80,
        platesReceived: 30,
        need: 50,
        estimated: false,
        current: true,
        inProgress: false,
        yesterdayHeadcount: 75,
      },
    ],
    ...over,
  };
}

export function fakeSiteApi(view: SiteView = siteView()): SiteApi {
  return {
    get: vi.fn(async () => view),
    setHeadcount: vi.fn(async (_s, _d, _m, n) => siteView({ today: [{ ...view.today[0]!, headcount: n }] })),
    pause: vi.fn(async (_s, paused) =>
      siteView({ paused, offersPausedUntil: paused ? '2026-12-19T13:30:00Z' : null }),
    ),
    update: vi.fn(async (_s, settings) => siteView(settings as Partial<SiteView>)),
    overview: vi.fn(),
  };
}
