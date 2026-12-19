import { vi } from 'vitest';
import type { ImpactApi, PublicImpact } from '../features/impact-dashboard/impactApi';

export function publicImpact(over: Partial<PublicImpact> = {}): PublicImpact {
  return {
    city: 'delhi',
    period: 'TODAY',
    from: '2026-12-18',
    to: '2026-12-18',
    tiles: { mealsServed: 1240, estimatedKg: 496, pctWithinSafeTime: 97 },
    updatedAt: '2026-12-18T15:59:30Z',
    ...over,
  };
}

export function fakeImpactApi(over: Partial<ImpactApi> = {}): ImpactApi {
  return {
    tiles: vi.fn(async () => publicImpact()),
    view: vi.fn(() => new Promise(() => {})) as ImpactApi['view'],
    me: vi.fn(() => new Promise(() => {})) as ImpactApi['me'],
    safetyMetrics: vi.fn(() => new Promise(() => {})) as ImpactApi['safetyMetrics'],
    hideJourney: vi.fn(async (listingId: string) => ({ listingId, journeyHidden: true as const })),
    ...over,
  };
}
