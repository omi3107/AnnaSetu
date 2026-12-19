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
  /** ROAD: real roads, ends trimmed (D27); AREA: line between area centres. */
  routeKind?: 'ROAD' | 'AREA';
}

export interface ViewResponses {
  'hunger-gap': { period: Period; rows: HungerGapRow[]; updatedAt: string };
  funnel: { period: Period; funnel: Funnel; updatedAt: string };
  'festive-calendar': { from: string; to: string; days: CalendarDay[]; updatedAt: string };
  'live-map': { period: Period; hotspots: Hotspot[]; updatedAt: string };
  'meal-journey': { journey: Journey | null; updatedAt: string };
}
export type ViewName = keyof ViewResponses;

export interface Totals extends Tiles {
  platesListed: number;
  platesDelivered: number;
  platesServed: number;
  platesDiscarded: number;
  platesOutcomeNotRecorded: number;
}

export interface ListingOutcome {
  listingId: string;
  confirmedAt: string | null;
  state: string;
  plates: number;
  delivered: number;
  served: number;
  notRecorded: number;
  discarded: number;
  reasons: string[];
}

export interface OrgSiteImpact {
  siteId: string;
  name: string | null;
  area: string | null;
  mealsServed: number;
  mealServices: { mealServiceId: string; name: string; mealsServed: number }[];
  headcount: number;
  platesReceived: number;
}

/** `GET /impact/me`: the active role's own scope only (criterion 9). */
export interface MyImpact {
  role: 'DONOR' | 'SITE_INCHARGE' | 'VOLUNTEER' | 'ORG_ADMIN' | 'PLATFORM_ADMIN';
  period: Period;
  from: string;
  to: string;
  totals: Totals;
  updatedAt: string;
  listings?: ListingOutcome[];
  sites?: OrgSiteImpact[];
  trend?: { date: string; headcount: number; platesReceived: number }[];
  fairness?: HungerGapRow[];
}

/** `GET /admin/safety-metrics`: Platform Admin only (D51). */
export interface SafetyMetricsData {
  period: Period;
  from: string;
  to: string;
  verdictCounts: { safe: number; caution: number; unsafe: number };
  unsafeAccepted: number;
  rejections: { step: string; reason: string; count: number }[];
  discards: { reason: string; count: number }[];
  outcomeNotRecorded: number;
  updatedAt: string;
}

export interface ImpactApi {
  tiles(period: Period): Promise<PublicImpact>;
  view<V extends ViewName>(name: V, period: Period): Promise<ViewResponses[V]>;
  /** Platform Admin only (D93). */
  hideJourney(listingId: string): Promise<{ listingId: string; journeyHidden: true }>;
  me(period: Period): Promise<MyImpact>;
  safetyMetrics(period: Period): Promise<SafetyMetricsData>;
}

export function createImpactApi(client: ApiClient = api): ImpactApi {
  return {
    tiles: (period) => client.get<PublicImpact>('/public/impact', { query: { city: 'delhi', period } }),
    view: (name, period) =>
      client.get(`/public/impact/views/${name}`, { query: { city: 'delhi', period } }),
    safetyMetrics: (period) => client.get<SafetyMetricsData>('/admin/safety-metrics', { query: { period } }),
    me: (period) => client.get<MyImpact>('/impact/me', { query: { period } }),
    hideJourney: (listingId) => client.post(`/admin/journeys/${encodeURIComponent(listingId)}/hide`, {}),
  };
}

export const ImpactApiContext = createContext<ImpactApi>(createImpactApi());
