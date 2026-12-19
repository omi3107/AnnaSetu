import type { ApiClient } from '../../lib/api';
import type {
  AccountStatus,
  AuditEntry,
  AuthSessionResponse,
  Donor,
  FestiveCalendarDay,
  FssaiLabel,
  FunnelStats,
  HotspotArea,
  HungerGapArea,
  ImpactSummary,
  Job,
  Listing,
  MealJourney,
  Notification,
  NotificationPrefs,
  Offer,
  Organization,
  OrgOverview,
  PaginatedResponse,
  SafetyMetrics,
  Site,
  TermsDocument,
  UploadPresignResponse,
  User,
  VerificationStatus,
  VolunteerProfile,
} from '../../types';
import type {
  AdminService,
  AuthService,
  ImpactService,
  JobService,
  ListingService,
  NotificationService,
  OfferService,
  ServiceRegistry,
  SiteService,
} from './contracts';
import { ENDPOINTS } from './endpoints';

export function createApiServices(client: ApiClient): ServiceRegistry {
  const auth: AuthService = {
    sendCode: (req) => client.post(ENDPOINTS.auth.sendCode, req),
    verifyCode: (req) => client.post<AuthSessionResponse>(ENDPOINTS.auth.verifyCode, req),
    getMe: () => client.get<User>(ENDPOINTS.me.profile),
    updateMe: (req) => client.patch<User>(ENDPOINTS.me.profile, req),
    signUpDonor: (req) => client.post<{ user: User; donor: Donor }>(ENDPOINTS.me.donorRole, req),
    onboardRole: ({ role, scopeId, ...body }) => client.post<User>(ENDPOINTS.me.roleOnboard(role, scopeId), body),
    getCurrentTerms: () => client.get<TermsDocument>(ENDPOINTS.terms.current),
    acceptTerms: (version) => client.post<void>(ENDPOINTS.me.terms, { version }),
    signOut: async () => undefined,
  };

  const listings: ListingService = {
    createDraft: () => client.post<Listing>(ENDPOINTS.listings.root, {}),
    listOwn: (state) => client.get<PaginatedResponse<Listing>>(ENDPOINTS.listings.root, { query: { state } }),
    getListing: (listingId, signal) => client.get<Listing>(ENDPOINTS.listings.byId(listingId), { signal }),
    presignUpload: (req) => client.post<UploadPresignResponse>(ENDPOINTS.uploads, req),
    submitVoiceTurn: (listingId, req) => client.post<Listing>(ENDPOINTS.listings.voiceTurns(listingId), req),
    skipFollowUp: (listingId) => client.post<Listing>(ENDPOINTS.listings.voiceSkip(listingId), {}),
    patchListing: (listingId, req) => client.patch<Listing>(ENDPOINTS.listings.byId(listingId), req),
    confirmListing: (listingId, decision) => client.post<Listing>(ENDPOINTS.listings.confirm(listingId), decision),
    withdrawListing: (listingId, reason) => client.post<Listing>(ENDPOINTS.listings.withdraw(listingId), { reason }),
    handleRemainder: (listingId, req) => client.post<Listing>(ENDPOINTS.listings.remainder(listingId), req),
    getFssaiLabel: (listingId) => client.get<FssaiLabel>(ENDPOINTS.listings.label(listingId)),
    getAuditTrail: (listingId) => client.get<AuditEntry[]>(ENDPOINTS.listings.audit(listingId)),
  };

  const offers: OfferService = {
    getSiteOffers: (siteId, state, signal) =>
      client.get<Offer[]>(ENDPOINTS.sites.offers(siteId), { query: { state }, signal }),
    acceptShare: (shareId, req) => client.post<Offer>(ENDPOINTS.shares.accept(shareId), req),
    rejectShare: (shareId, reason) => client.post<Offer>(ENDPOINTS.shares.reject(shareId), { reason }),
    cancelShare: (shareId, reason) => client.post<Offer>(ENDPOINTS.shares.cancel(shareId), { reason }),
  };

  const sites: SiteService = {
    getSite: (siteId, signal) => client.get<Site>(ENDPOINTS.sites.byId(siteId), { signal }),
    setHeadcount: (siteId, date, mealServiceId, headcount) =>
      client.put<Site>(ENDPOINTS.sites.headcount(siteId, date, mealServiceId), { headcount }),
    pauseOffers: (siteId, paused, reason) => client.post<Site>(ENDPOINTS.sites.pause(siteId), { paused, reason }),
    updateSite: (siteId, req) => client.patch<Site>(ENDPOINTS.sites.byId(siteId), req),
    getSiteJobs: (siteId, state, signal) =>
      client.get<Job[]>(ENDPOINTS.sites.jobs(siteId), { query: { state }, signal }),
    getOrgOverview: (orgId, signal) => client.get<OrgOverview>(ENDPOINTS.orgs.overview(orgId), { signal }),
  };

  const jobs: JobService = {
    getOpenShares: (orgId, signal) => client.get<Offer[]>(ENDPOINTS.orgs.openShares(orgId), { signal }),
    getMyJobs: (state, signal) => client.get<Job[]>(ENDPOINTS.volunteers.jobs, { query: { state }, signal }),
    getVolunteerProfile: () => client.get<VolunteerProfile>(ENDPOINTS.volunteers.me),
    updateVolunteerProfile: (req) => client.patch<VolunteerProfile>(ENDPOINTS.volunteers.me, req),
    completeTraining: () => client.post<VolunteerProfile>(ENDPOINTS.volunteers.trainingComplete, {}),
    getJob: (jobId, signal) => client.get<Job>(ENDPOINTS.jobs.byId(jobId), { signal }),
    claimShare: (shareId, req) => client.post<Job>(ENDPOINTS.shares.claim(shareId), req),
    startTrip: (jobId) => client.post<Job>(ENDPOINTS.jobs.startTrip(jobId), {}),
    releaseJob: (jobId, reason) => client.post<Job>(ENDPOINTS.jobs.release(jobId), { reason }),
    submitPickup: (jobId, req) => client.post<Job>(ENDPOINTS.jobs.pickup(jobId), req),
    uploadSplitProof: (jobId, req) => client.post<Job>(ENDPOINTS.jobs.splitProof(jobId), req),
    submitHandover: (jobId, photoKey) => client.post<Job>(ENDPOINTS.jobs.handover(jobId), { photoKey }),
    confirmDelivery: (jobId, decision) => client.post<Job>(ENDPOINTS.jobs.confirmDelivery(jobId), decision),
    recordSiteOutcome: (jobId, req) => client.post<Job>(ENDPOINTS.jobs.siteOutcome(jobId), req),
    discardJob: (jobId, reason) => client.post<Job>(ENDPOINTS.jobs.discard(jobId), { reason }),
    postPositions: (jobId, positions) => client.post<void>(ENDPOINTS.jobs.positions(jobId), { positions }),
    getLatestPosition: (jobId) => client.get<Job['latestPosition'] | null>(ENDPOINTS.jobs.position(jobId)),
  };

  const notifications: NotificationService = {
    list: (unreadOnly, signal) =>
      client.get<Notification[]>(ENDPOINTS.notifications.root, { query: { unread: unreadOnly }, signal }),
    markRead: (id) => client.post<void>(ENDPOINTS.notifications.read(id), {}),
    markAllRead: () => client.post<void>(ENDPOINTS.notifications.readAll, {}),
    updatePrefs: (prefs) => client.put<NotificationPrefs>(ENDPOINTS.me.notificationPrefs, prefs),
  };

  const impact: ImpactService = {
    getPublicSummary: (query, signal) =>
      client.get<ImpactSummary>(ENDPOINTS.impact.publicSummary, { query: { ...query }, signal }),
    getHungerGap: (query) => client.get<HungerGapArea[]>(ENDPOINTS.impact.publicView('hunger-gap'), { query: { ...query } }),
    getFunnel: (query) => client.get<FunnelStats>(ENDPOINTS.impact.publicView('funnel'), { query: { ...query } }),
    getLiveMap: (query) => client.get<HotspotArea[]>(ENDPOINTS.impact.publicView('live-map'), { query: { ...query } }),
    getMealJourney: (query) => client.get<MealJourney | null>(ENDPOINTS.impact.publicView('meal-journey'), { query: { ...query } }),
    getFestiveCalendar: (query) =>
      client.get<FestiveCalendarDay[]>(ENDPOINTS.impact.publicView('festive-calendar'), { query: { ...query } }),
    getRoleImpact: (period) => client.get(ENDPOINTS.impact.me, { query: { period } }),
    getSafetyMetrics: (period) => client.get<SafetyMetrics>(ENDPOINTS.admin.safetyMetrics, { query: { period } }),
    hideMealJourney: (listingId) => client.post<void>(ENDPOINTS.admin.hideJourney(listingId), {}),
  };

  const admin: AdminService = {
    listOrgs: (status?: VerificationStatus) => client.get<Organization[]>(ENDPOINTS.admin.orgs, { query: { status } }),
    listDonors: (status?: AccountStatus) => client.get<Donor[]>(ENDPOINTS.admin.donors, { query: { status } }),
    setOrgStatus: (orgId, status, reason) => client.post<Organization>(ENDPOINTS.admin.orgStatus(orgId), { status, reason }),
    setDonorStatus: (donorId, status, reason) =>
      client.post<Donor>(ENDPOINTS.admin.donorStatus(donorId), { status, reason }),
    getAlerts: () => client.get<AuditEntry[]>(ENDPOINTS.admin.alerts),
  };

  return { auth, listings, offers, sites, jobs, notifications, impact, admin };
}
