import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import type { Reason, Verdict } from '../food-safety';

/** An accepted Share still needing Volunteers (api.md §7; areas only, D27). */
export interface OpenShare {
  shareId: string;
  listingId: string;
  pickupArea: string | null;
  siteArea: string | null;
  sensitive: boolean;
  platesAccepted: number;
  platesUnclaimed: number;
  distanceKm: number | null;
  dishes: { name: string | null; diet: string | null }[];
  verdict: Verdict;
  safeUntil: string;
  expired: boolean;
  acceptedAt: string;
}

export interface OpenShares {
  available: boolean;
  trainingCompleted: boolean;
  capacityPlates: number | null;
  minClaimPlates: number;
  items: OpenShare[];
}

export type JobState =
  | 'ASSIGNED'
  | 'PICKED_UP'
  | 'HANDED_OVER'
  | 'DELIVERED'
  | 'REJECTED_AT_PICKUP'
  | 'DISCARDED'
  | 'CANCELLED';

export const ACTIVE_JOB_STATES: readonly JobState[] = ['ASSIGNED', 'PICKED_UP', 'HANDED_OVER'];

/** A Job. Exact addresses only for its own Volunteer while active (D27). */
export interface Job {
  jobId: string;
  shareId: string;
  listingId: string;
  siteId: string;
  state: JobState;
  plates: number;
  platesActual: number | null;
  assignedAt: string;
  tripStartedAt: string | null;
  pickupArea: string | null;
  siteArea: string | null;
  sensitive: boolean;
  verdict: Verdict;
  reasons: Reason[];
  safeUntil: string;
  expired: boolean;
  pickupAddress?: { lat: number; lng: number; area?: string; line1?: string; city?: string };
  siteName?: string;
  siteLocation?: { lat: number; lng: number };
}

export interface JobsApi {
  openShares(orgId: string): Promise<OpenShares>;
  claim(shareId: string, plates: number): Promise<Job>;
  myJobs(): Promise<Job[]>;
  release(jobId: string, reason: string): Promise<void>;
}

const enc = encodeURIComponent;

export function createJobsApi(client: ApiClient = api): JobsApi {
  return {
    openShares: (orgId) => client.get<OpenShares>(`/orgs/${enc(orgId)}/open-shares`),
    claim: (shareId, plates) => client.post<Job>(`/shares/${enc(shareId)}/claim`, { plates }),
    myJobs: async () => (await client.get<{ items: Job[] }>('/volunteers/me/jobs')).items,
    release: async (jobId, reason) => {
      await client.post(`/jobs/${enc(jobId)}/release`, { reason });
    },
  };
}

export const JobsApiContext = createContext<JobsApi>(createJobsApi());
