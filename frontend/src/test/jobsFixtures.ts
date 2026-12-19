import { vi } from 'vitest';
import type { Job, JobsApi, OpenShare, OpenShares } from '../features/jobs-tracking/jobsApi';

export function openShare(over: Partial<OpenShare> = {}): OpenShare {
  return {
    shareId: 's1',
    listingId: 'L1',
    pickupArea: 'Connaught Place',
    siteArea: 'Sector 3',
    sensitive: true,
    platesAccepted: 150,
    platesUnclaimed: 150,
    distanceKm: 3.2,
    dishes: [{ name: 'Dal', diet: 'VEG' }],
    verdict: 'SAFE',
    safeUntil: '2099-12-18T16:30:00Z',
    expired: false,
    acceptedAt: '2026-12-18T11:30:00Z',
    ...over,
  };
}

export function job(over: Partial<Job> = {}): Job {
  return {
    jobId: 'j1',
    shareId: 's1',
    listingId: 'L1',
    siteId: 'S1',
    state: 'ASSIGNED',
    plates: 40,
    platesActual: null,
    assignedAt: '2026-12-18T11:35:00Z',
    tripStartedAt: null,
    leg: null,
    expectedArrival: null,
    arrivalCaution: false,
    simulated: false,
    pickupArea: 'Connaught Place',
    siteArea: 'Sector 3',
    sensitive: true,
    verdict: 'SAFE',
    reasons: [],
    safeUntil: '2099-12-18T16:30:00Z',
    expired: false,
    pickupAddress: { lat: 28.63, lng: 77.21, line1: '12 Janpath' },
    siteName: "Women's shelter",
    siteLocation: { lat: 28.65, lng: 77.22 },
    ...over,
  };
}

export function shares(over: Partial<OpenShares> = {}): OpenShares {
  return { available: true, trainingCompleted: true, capacityPlates: 40, minClaimPlates: 10, items: [openShare()], ...over };
}

export function fakeJobsApi(over: Partial<JobsApi> = {}): JobsApi {
  return {
    openShares: vi.fn(async () => shares()),
    claim: vi.fn(async () => job()),
    myJobs: vi.fn(async () => []),
    release: vi.fn(async () => undefined),
    startTrip: vi.fn(async () => job({ tripStartedAt: '2026-12-18T11:40:00Z', leg: 'PICKUP' })),
    postPositions: vi.fn(async () => ({ accepted: 1, expectedArrival: null })),
    listingJobs: vi.fn(async () => []),
    siteJobs: vi.fn(async () => []),
    uploadPhoto: vi.fn(async () => 'jobs/j1/SPLIT_PROOF/p.jpg'),
    splitProof: vi.fn(async () => undefined),
    pickup: vi.fn(async () => job({ state: 'PICKED_UP', leg: 'DELIVERY' })),
    handover: vi.fn(async () => job({ state: 'HANDED_OVER' })),
    confirmDelivery: vi.fn(async () => job({ state: 'DELIVERED', platesDelivered: 40 })),
    discard: vi.fn(async () => job({ state: 'DISCARDED' })),
    orgActiveJobs: vi.fn(async () => ({ sites: [], items: [] })),
    siteOutcome: vi.fn(async () => job({ state: 'DELIVERED', siteOutcome: 'SERVED' })),
    ...over,
  } as JobsApi;
}

