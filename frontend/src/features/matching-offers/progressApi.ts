import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import type { RemainderAction } from './RemainderSheet';

/** A Share as the Donor sees it: Site area only (D27). */
export interface ShareProgress {
  shareId: string;
  siteArea: string | null;
  state: 'OFFERED' | 'ACCEPTED' | 'REJECTED' | 'TIMED_OUT' | 'WITHDRAWN' | 'CANCELLED' | 'COMPLETED';
  platesOffered: number;
  platesAccepted: number | null;
  caution: boolean;
  isTopUp: boolean;
  replyBy: string | null;
  reason: string | null;
}

export interface ListingProgress {
  listingId: string;
  state: string;
  plates: number;
  discardedPlates?: number;
  matching?: { status: 'OFFERING' | 'EXHAUSTED' | 'DONE'; unplacedPlates: number; remainderAction: string | null };
}

export interface ProgressApi {
  get(listingId: string): Promise<{ listing: ListingProgress; shares: ShareProgress[] }>;
  remainder(listingId: string, action: RemainderAction, reason?: string): Promise<void>;
  withdraw(listingId: string, reason?: string): Promise<void>;
  reduce(listingId: string, plates: number): Promise<void>;
}

export function createProgressApi(client: ApiClient = api): ProgressApi {
  const id = encodeURIComponent;
  return {
    get: async (listingId) => {
      const out = await client.get<{ listing: ListingProgress; shares?: ShareProgress[] }>(`/listings/${id(listingId)}`);
      return { listing: out.listing, shares: out.shares ?? [] };
    },
    remainder: async (listingId, action, reason) => {
      await client.post(`/listings/${id(listingId)}/remainder`, { action, ...(reason ? { reason } : {}) });
    },
    withdraw: async (listingId, reason) => {
      await client.post(`/listings/${id(listingId)}/withdraw`, reason ? { reason } : {});
    },
    reduce: async (listingId, plates) => {
      await client.patch(`/listings/${id(listingId)}`, { plates });
    },
  };
}

export const ProgressApiContext = createContext<ProgressApi>(createProgressApi());
