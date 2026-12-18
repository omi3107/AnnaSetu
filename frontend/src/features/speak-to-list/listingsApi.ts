import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import { compressImage } from './compressImage';
import type { DraftPatch, DraftReview, Listing } from './types';
import type { DecisionBody } from '../food-safety';

/** Draft Listing calls the review form needs; a fake replaces it in tests. */
export interface ListingsApi {
  create(): Promise<Listing>;
  get(listingId: string): Promise<DraftReview>;
  patch(listingId: string, patch: DraftPatch): Promise<DraftReview>;
  confirm(listingId: string, body: DecisionBody): Promise<Listing>;
  /** Compress, get a presigned PUT, upload; returns the photo key. */
  uploadPhoto(listingId: string, file: File): Promise<string>;
}

export function createListingsApi(
  client: ApiClient = api,
  deps: { compress?: typeof compressImage; fetch?: typeof fetch } = {},
): ListingsApi {
  const compress = deps.compress ?? compressImage;
  const put = deps.fetch ?? ((...args: Parameters<typeof fetch>) => fetch(...args));
  return {
    create: () => client.post<Listing>('/listings', {}),
    get: (id) => client.get<DraftReview>(`/listings/${id}`),
    patch: (id, patch) => client.patch<DraftReview>(`/listings/${id}`, patch),
    confirm: (id, body) => client.post<Listing>(`/listings/${id}/confirm`, body),
    async uploadPhoto(id, file) {
      const blob = await compress(file);
      const slot = await client.post<{ key: string; url: string }>('/uploads', {
        kind: 'PHOTO',
        listingId: id,
        contentType: 'image/jpeg',
      });
      const res = await put(slot.url, { method: 'PUT', headers: { 'Content-Type': 'image/jpeg' }, body: blob });
      if (!res.ok) throw new Error(`Upload failed (${res.status})`);
      return slot.key;
    },
  };
}

export const listingsApi = createListingsApi();

/** Lets tests swap in a fake without touching the routes. */
export const ListingsApiContext = createContext<ListingsApi>(listingsApi);
