import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import type { DecisionBody, Reason, Verdict } from '../food-safety';
import { compressImage } from '../speak-to-list/compressImage';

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
  leg: 'PICKUP' | 'DELIVERY' | null;
  expectedArrival: string | null;
  arrivalCaution: boolean;
  simulated: boolean;
  /** Only for watchers of the current leg (D27). */
  position?: { lat: number; lng: number; at: string; stale: boolean };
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
  /** Indivisible Dish split (D74, D79): only on the Volunteer's own Assigned Job. */
  split?: SplitInfo | null;
  handedOverAt?: string | null;
  deliveredAt?: string | null;
  /** Meals Served counted by Delivery (D46). */
  platesDelivered?: number | null;
  endReason?: string | null;
  /** Only for the Site In-charge while Handed Over. */
  handoverPhotoUrl?: string;
  handoverNoPhotoReason?: string | null;
  /** After Delivery; NOT_RECORDED never counts as Served (D53). */
  siteOutcome?: SiteOutcome | 'NOT_RECORDED' | null;
  platesServed?: number | null;
  outcomeReason?: string | null;
}

/** Org Admin map: own Sites and their active Jobs (D27, D92). */
export interface OrgActiveJobs {
  sites: { siteId: string; name: string | null; area: string | null; location: { lat: number; lng: number } | null }[];
  items: Job[];
}

export type SiteOutcome = 'SERVED' | 'PARTLY_SERVED' | 'DISCARDED';
export interface OutcomeBody {
  outcome: SiteOutcome;
  platesServed?: number;
  reason?: string;
}

export type PhotoOrReason = { photoKey: string } | { cannotPhotograph: string };

export interface SplitInfo {
  duty: boolean;
  dishIds: string[];
  dishNames: Record<string, string | null>;
  myRatios: Record<string, number>;
  doneBy: string | null;
  proofUrl?: string;
  cannotPhotographReason?: string | null;
}

export interface JobsApi {
  openShares(orgId: string): Promise<OpenShares>;
  claim(shareId: string, plates: number): Promise<Job>;
  myJobs(): Promise<Job[]>;
  release(jobId: string, reason: string): Promise<void>;
  startTrip(jobId: string): Promise<Job>;
  postPositions(jobId: string, positions: Fix[]): Promise<{ accepted: number; expectedArrival: string | null }>;
  listingJobs(listingId: string): Promise<Job[]>;
  siteJobs(siteId: string): Promise<Job[]>;
  pickup(jobId: string, body: PickupBody): Promise<Job>;
  /** Compress, get a presigned PUT, upload; returns the photo key. */
  uploadPhoto(jobId: string, kind: 'SPLIT_PROOF' | 'HANDOVER', file: File): Promise<string>;
  splitProof(jobId: string, body: PhotoOrReason): Promise<void>;
  handover(jobId: string, body: PhotoOrReason): Promise<Job>;
  confirmDelivery(jobId: string, body: DecisionBody): Promise<Job>;
  discard(jobId: string, reason: string): Promise<Job>;
  siteOutcome(jobId: string, body: OutcomeBody): Promise<Job>;
  orgActiveJobs(orgId: string): Promise<OrgActiveJobs>;
}

export const CHECKLIST_ITEMS = ['looksOk', 'smellsOk', 'containersClean', 'dietsApart', 'fssaiLabel'] as const;
export type ChecklistItem = (typeof CHECKLIST_ITEMS)[number];
export const HOLDING_STATES = ['HOT', 'ROOM_TEMP', 'CHILLED'] as const;

export interface PickupBody extends DecisionBody {
  checklist: Record<ChecklistItem, boolean>;
  holdingState: (typeof HOLDING_STATES)[number];
  platesActual?: number;
}

export interface Fix {
  lat: number;
  lng: number;
  accuracyM?: number;
  at: string;
}

const enc = encodeURIComponent;

export function createJobsApi(client: ApiClient = api, put: typeof fetch = (...a) => fetch(...a)): JobsApi {
  return {
    async uploadPhoto(jobId, kind, file) {
      const blob = await compressImage(file);
      const slot = await client.post<{ key: string; url: string }>('/uploads', { kind, jobId, contentType: 'image/jpeg' });
      const res = await put(slot.url, { method: 'PUT', headers: { 'Content-Type': 'image/jpeg' }, body: blob });
      if (!res.ok) throw new Error(`Upload failed (${res.status})`);
      return slot.key;
    },
    splitProof: async (jobId, body) => {
      await client.post(`/jobs/${enc(jobId)}/split-proof`, body);
    },
    openShares: (orgId) => client.get<OpenShares>(`/orgs/${enc(orgId)}/open-shares`),
    claim: (shareId, plates) => client.post<Job>(`/shares/${enc(shareId)}/claim`, { plates }),
    myJobs: async () => (await client.get<{ items: Job[] }>('/volunteers/me/jobs')).items,
    release: async (jobId, reason) => {
      await client.post(`/jobs/${enc(jobId)}/release`, { reason });
    },
    startTrip: (jobId) => client.post<Job>(`/jobs/${enc(jobId)}/start-trip`, {}),
    postPositions: (jobId, positions) => client.post(`/jobs/${enc(jobId)}/positions`, { positions }),
    listingJobs: async (listingId) => (await client.get<{ items: Job[] }>(`/listings/${enc(listingId)}/jobs`)).items,
    pickup: (jobId, body) => client.post<Job>(`/jobs/${enc(jobId)}/pickup`, body),
    handover: (jobId, body) => client.post<Job>(`/jobs/${enc(jobId)}/handover`, body),
    confirmDelivery: (jobId, body) => client.post<Job>(`/jobs/${enc(jobId)}/confirm-delivery`, body),
    discard: (jobId, reason) => client.post<Job>(`/jobs/${enc(jobId)}/discard`, { reason }),
    siteOutcome: (jobId, body) => client.post<Job>(`/jobs/${enc(jobId)}/site-outcome`, body),
    orgActiveJobs: (orgId) => client.get<OrgActiveJobs>(`/orgs/${enc(orgId)}/active-jobs`),
    siteJobs: async (siteId) => (await client.get<{ items: Job[] }>(`/sites/${enc(siteId)}/jobs`)).items,
  };
}

export const JobsApiContext = createContext<JobsApi>(createJobsApi());
