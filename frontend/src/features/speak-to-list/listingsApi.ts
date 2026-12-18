import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import { compressImage } from './compressImage';
import type { DraftPatch, DraftReview, Intake, Listing } from './types';
import type { DecisionBody } from '../food-safety';

/** Draft Listing calls the review form needs; a fake replaces it in tests. */
export interface ListingsApi {
  create(): Promise<Listing>;
  get(listingId: string): Promise<DraftReview>;
  patch(listingId: string, patch: DraftPatch): Promise<DraftReview>;
  confirm(listingId: string, body: DecisionBody): Promise<Listing>;
  /** Compress, get a presigned PUT, upload; returns the photo key. */
  uploadPhoto(listingId: string, file: File): Promise<string>;
  /** Typed (`text`) or recorded (`audioKey`) Turn; extraction runs async (202). */
  turn(listingId: string, body: { text: string } | { audioKey: string }): Promise<{ intake: Intake }>;
  skip(listingId: string): Promise<{ intake: Intake }>;
  /** Presigned PUT for a recording, retried with backoff; returns the audio key. */
  uploadAudio(listingId: string, blob: Blob, signal?: AbortSignal): Promise<string>;
}

const RETRY_DELAYS_MS = [1000, 3000, 8000];

export function createListingsApi(
  client: ApiClient = api,
  deps: { compress?: typeof compressImage; fetch?: typeof fetch; retryDelay?: number } = {},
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
    turn: (id, body) => client.post<{ intake: Intake }>(`/listings/${id}/voice-turns`, body),
    skip: (id) => client.post<{ intake: Intake }>(`/listings/${id}/voice-turns/skip`, {}),
    async uploadAudio(id, blob, signal) {
      const contentType = (blob.type || 'audio/webm').split(';')[0] ?? 'audio/webm';
      const slot = await client.post<{ key: string; url: string }>('/uploads', { kind: 'AUDIO', listingId: id, contentType });
      for (let attempt = 0; ; attempt++) {
        try {
          const res = await put(slot.url, { method: 'PUT', headers: { 'Content-Type': contentType }, body: blob, signal });
          if (res.ok) return slot.key;
          throw new Error(`Upload failed (${res.status})`);
        } catch (e) {
          if (signal?.aborted || attempt >= RETRY_DELAYS_MS.length) throw e;
          await new Promise((r) => setTimeout(r, deps.retryDelay ?? RETRY_DELAYS_MS[attempt]));
        }
      }
    },
  };
}

export const listingsApi = createListingsApi();

/** Lets tests swap in a fake without touching the routes. */
export const ListingsApiContext = createContext<ListingsApi>(listingsApi);
