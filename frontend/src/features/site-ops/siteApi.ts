import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';

export type Diet = 'VEG' | 'NON_VEG' | 'JAIN';

export interface MealServiceDef {
  mealServiceId?: string;
  name: string;
  start: string; // HH:MM, India time
  end: string;
}

/** One of today's Meal Services with its Headcount and Need (api.md §6, D92). */
export interface MealServiceToday {
  mealServiceId: string;
  name: string;
  start: string;
  end: string;
  date: string;
  headcount: number | null;
  platesReceived: number;
  need: number;
  estimated: boolean;
  current: boolean;
  inProgress: boolean;
  yesterdayHeadcount: number | null;
}

/** `GET /sites/{siteId}`: own Site, exact address included (D27). */
export interface SiteView {
  siteId: string;
  orgId: string;
  name?: string;
  area?: string;
  city?: string;
  location?: { lat: number; lng: number };
  exactAddress?: string;
  sensitive: boolean;
  capacity: number;
  diets: Diet[];
  canReheat: boolean;
  storagePlates: number;
  mealServices: MealServiceDef[];
  paused: boolean;
  offersPausedUntil: string | null;
  pauseReason: string | null;
  today: MealServiceToday[];
  pendingOffers: number;
}

export type SiteSettings = Partial<{
  storagePlates: number;
  mealServices: MealServiceDef[];
  diets: Diet[];
  canReheat: boolean;
  sensitive: boolean;
  exactAddress: string;
  location: { lat: number; lng: number };
}>;

export interface SiteApi {
  get(siteId: string): Promise<SiteView>;
  setHeadcount(siteId: string, date: string, mealServiceId: string, headcount: number): Promise<SiteView>;
  pause(siteId: string, paused: boolean, reason?: string): Promise<SiteView>;
  update(siteId: string, settings: SiteSettings): Promise<SiteView>;
}

const path = (siteId: string) => `/sites/${encodeURIComponent(siteId)}`;

export function createSiteApi(client: ApiClient = api): SiteApi {
  return {
    get: (siteId) => client.get<SiteView>(path(siteId)),
    setHeadcount: (siteId, date, mealServiceId, headcount) =>
      client.put<SiteView>(
        `${path(siteId)}/headcount/${encodeURIComponent(date)}/${encodeURIComponent(mealServiceId)}`,
        { headcount },
      ),
    pause: (siteId, paused, reason) =>
      client.post<SiteView>(`${path(siteId)}/pause`, reason ? { paused, reason } : { paused }),
    update: (siteId, settings) => client.patch<SiteView>(path(siteId), settings),
  };
}

export const SiteApiContext = createContext<SiteApi>(createSiteApi());
