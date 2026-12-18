import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import type { DecisionBody, Reason, Verdict } from '../food-safety';

/** An Offer as the Site In-charge sees it (api.md §5; pickup area only, D27). */
export interface Offer {
  shareId: string;
  listingId: string;
  siteId: string;
  state: 'OFFERED' | 'ACCEPTED' | 'REJECTED' | 'TIMED_OUT' | 'WITHDRAWN' | 'CANCELLED';
  platesOffered: number;
  platesAccepted: number | null;
  dishes: { dishId: string; name: string | null; diet: string | null; ratio: number; indivisible: boolean }[];
  verdict: Verdict;
  reasons: Reason[];
  safeUntil: string;
  expired: boolean;
  pickupArea: string | null;
  expectedArrival: string;
  matchReason: { distanceKm: number; travelMin: number; need: number; marginMin: number };
  reasonCodes: string[];
  caution: boolean;
  isTopUp: boolean;
  offeredAt: string;
  replyBy: string;
}

export interface OffersApi {
  list(siteId: string): Promise<Offer[]>;
  accept(shareId: string, body: DecisionBody & { plates?: number }): Promise<void>;
  reject(shareId: string, reason: string): Promise<void>;
}

export function createOffersApi(client: ApiClient = api): OffersApi {
  return {
    list: async (siteId) =>
      (await client.get<{ items: Offer[] }>(`/sites/${encodeURIComponent(siteId)}/offers?state=OFFERED`)).items,
    accept: async (shareId, body) => {
      await client.post(`/shares/${encodeURIComponent(shareId)}/accept`, body);
    },
    reject: async (shareId, reason) => {
      await client.post(`/shares/${encodeURIComponent(shareId)}/reject`, { reason });
    },
  };
}

export const OffersApiContext = createContext<OffersApi>(createOffersApi());
