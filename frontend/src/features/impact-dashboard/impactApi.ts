import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';

/** Spec: docs/specs/impact-dashboard.md · api.md §11 */
export type Period = 'TODAY' | 'WEEK' | 'WINTER';
export const PERIODS: Period[] = ['TODAY', 'WEEK', 'WINTER'];

export type AreaName = { en: string; hi: string };

export interface Tiles {
  mealsServed: number;
  estimatedKg: number;
  pctWithinSafeTime: number | null;
}

/** `GET /public/impact`: city headline tiles (D50, D51, D73). */
export interface PublicImpact {
  city: string;
  period: Period;
  from: string;
  to: string;
  tiles: Tiles;
  updatedAt: string;
}

export interface HungerGapRow {
  areaId: string;
  areaName: AreaName;
  mealService: string;
  headcount: number;
  fed: number;
  pctFed: number;
}

export interface Funnel {
  listed: number;
  delivered: number;
  served: number;
  notRecorded: number;
  discarded: number;
}

export interface CalendarDay {
  date: string;
  mealsServed: number;
}

export interface Hotspot {
  areaId: string;
  areaName: AreaName;
  lat: number;
  lng: number;
  radiusMeters: number;
  mealsServed: number;
}

export interface JourneyStep {
  step: 'COOKED' | 'LISTED' | 'ACCEPTED' | 'PICKED_UP' | 'DELIVERED' | 'SERVED';
  at: string;
}

export interface Journey {
  listingId: string;
  donorType: string | null;
  plates: number;
  photoKey: string | null;
  photoUrl?: string | null;
  pickupArea: { id: string; name: AreaName };
  siteArea: { id: string; name: AreaName };
  steps: JourneyStep[];
  timeToPlateMinutes: number | null;
  route: [number, number][];
}

export interface ViewResponses {
  'hunger-gap': { period: Period; rows: HungerGapRow[]; updatedAt: string };
  funnel: { period: Period; funnel: Funnel; updatedAt: string };
  'festive-calendar': { from: string; to: string; days: CalendarDay[]; updatedAt: string };
  'live-map': { period: Period; hotspots: Hotspot[]; updatedAt: string };
  'meal-journey': { journey: Journey | null; updatedAt: string };
}
export type ViewName = keyof ViewResponses;

export interface ImpactApi {
  tiles(period: Period): Promise<PublicImpact>;
  view<V extends ViewName>(name: V, period: Period): Promise<ViewResponses[V]>;
  /** Platform Admin only (D93). */
  hideJourney(listingId: string): Promise<{ listingId: string; journeyHidden: true }>;
}

export function createImpactApi(client: ApiClient = api): ImpactApi {
  return {
    tiles: (period) => client.get<PublicImpact>('/public/impact', { query: { city: 'delhi', period } }),
    view: (name, period) =>
      client.get(`/public/impact/views/${name}`, { query: { city: 'delhi', period } }),
    hideJourney: (listingId) => client.post(`/admin/journeys/${encodeURIComponent(listingId)}/hide`, {}),
  };
}

export const ImpactApiContext = createContext<ImpactApi>(createImpactApi());
