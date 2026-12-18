import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import type { Me } from './types';

/** `{text, lat, lng, area, city}`: a Donor pickup address (data-model §2.1). */
export interface Place {
  text: string;
  lat: number;
  lng: number;
  area: string;
  city: string;
}

export interface Terms {
  version: string;
  text: Record<string, string[]>;
}

export interface DonorSignUpBody {
  donorType: string;
  businessName: string;
  fssaiNumber: string | null;
  licensedCaterer: { name: string; fssaiNumber: string } | null;
  pickupAddress: Place;
  termsVersion: string;
}

export interface DonorProfile {
  donorId: string;
  businessName: string;
  termsVersion: string;
}

/** Donor sign-up calls; a fake replaces it in tests. */
export interface DonorApi {
  terms(): Promise<Terms>;
  searchPlaces(q: string): Promise<Place[]>;
  reversePlace(lat: number, lng: number): Promise<Place[]>;
  signUp(body: DonorSignUpBody): Promise<{ donor: DonorProfile; me: Me }>;
  acceptTerms(version: string): Promise<{ termsVersion: string }>;
}

export function createDonorApi(client: ApiClient = api): DonorApi {
  return {
    terms: () => client.get<Terms>('/terms/current'),
    searchPlaces: async (q) =>
      (await client.get<{ results: Place[] }>(`/places/search?q=${encodeURIComponent(q)}`)).results,
    reversePlace: async (lat, lng) =>
      (await client.get<{ results: Place[] }>(`/places/reverse?lat=${lat}&lng=${lng}`)).results,
    signUp: (body) => client.post('/me/roles/donor', body),
    acceptTerms: (version) => client.post('/me/terms', { version }),
  };
}

export const donorApi = createDonorApi();
export const DonorApiContext = createContext<DonorApi>(donorApi);
