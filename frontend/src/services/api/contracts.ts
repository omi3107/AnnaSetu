import type {
  AcceptShareRequest,
  AccountStatus,
  AuditEntry,
  AuthSessionResponse,
  ClaimShareRequest,
  DecisionBody,
  Donor,
  DonorSignUpRequest,
  FestiveCalendarDay,
  FssaiLabel,
  FunnelStats,
  HotspotArea,
  HungerGapArea,
  ImpactPeriod,
  ImpactQuery,
  ImpactSummary,
  Job,
  Listing,
  ListingState,
  MealJourney,
  Notification,
  NotificationPrefs,
  Offer,
  Organization,
  OrgOverview,
  PaginatedResponse,
  PatchListingRequest,
  PickupJobRequest,
  RemainderActionRequest,
  RoleImpactResponse,
  RoleOnboardRequest,
  SafetyMetrics,
  Share,
  SignInSendCodeRequest,
  SignInVerifyCodeRequest,
  Site,
  SiteOutcomeRequest,
  SplitProofRequest,
  TermsDocument,
  UpdateProfileRequest,
  UpdateSiteRequest,
  UpdateVolunteerRequest,
  UploadPresignRequest,
  UploadPresignResponse,
  User,
  VerificationStatus,
  VoiceTurnRequest,
  VolunteerProfile,
} from '../../types';

export interface AuthService {
  sendCode(req: SignInSendCodeRequest): Promise<{ sent: true; hint?: string }>;
  verifyCode(req: SignInVerifyCodeRequest): Promise<AuthSessionResponse>;
  getMe(): Promise<User>;
  updateMe(req: UpdateProfileRequest): Promise<User>;
  signUpDonor(req: DonorSignUpRequest): Promise<{ user: User; donor: Donor }>;
  onboardRole(req: RoleOnboardRequest): Promise<User>;
  getCurrentTerms(): Promise<TermsDocument>;
  acceptTerms(version: string): Promise<void>;
  signOut(): Promise<void>;
}

export interface ListingService {
  createDraft(): Promise<Listing>;
  listOwn(state?: ListingState): Promise<PaginatedResponse<Listing>>;
  getListing(listingId: string, signal?: AbortSignal): Promise<Listing>;
  presignUpload(req: UploadPresignRequest): Promise<UploadPresignResponse>;
  submitVoiceTurn(listingId: string, req: VoiceTurnRequest): Promise<Listing>;
  skipFollowUp(listingId: string): Promise<Listing>;
  patchListing(listingId: string, req: PatchListingRequest): Promise<Listing>;
  confirmListing(listingId: string, decision: DecisionBody): Promise<Listing>;
  withdrawListing(listingId: string, reason: string): Promise<Listing>;
  handleRemainder(listingId: string, req: RemainderActionRequest): Promise<Listing>;
  getFssaiLabel(listingId: string): Promise<FssaiLabel>;
  getAuditTrail(listingId: string): Promise<AuditEntry[]>;
}

export interface OfferService {
  getSiteOffers(siteId: string, state?: Share['state'], signal?: AbortSignal): Promise<Offer[]>;
  acceptShare(shareId: string, req: AcceptShareRequest): Promise<Offer>;
  rejectShare(shareId: string, reason: string): Promise<Offer>;
  cancelShare(shareId: string, reason: string): Promise<Offer>;
}

export interface SiteService {
  getSite(siteId: string, signal?: AbortSignal): Promise<Site>;
  setHeadcount(siteId: string, date: string, mealServiceId: string, headcount: number): Promise<Site>;
  pauseOffers(siteId: string, paused: boolean, reason?: string): Promise<Site>;
  updateSite(siteId: string, req: UpdateSiteRequest): Promise<Site>;
  getSiteJobs(siteId: string, state?: Job['state'], signal?: AbortSignal): Promise<Job[]>;
  getOrgOverview(orgId: string, signal?: AbortSignal): Promise<OrgOverview>;
}

export interface JobService {
  getOpenShares(orgId: string, signal?: AbortSignal): Promise<Offer[]>;
  getMyJobs(state?: Job['state'], signal?: AbortSignal): Promise<Job[]>;
  getVolunteerProfile(): Promise<VolunteerProfile>;
  updateVolunteerProfile(req: UpdateVolunteerRequest): Promise<VolunteerProfile>;
  completeTraining(): Promise<VolunteerProfile>;
  getJob(jobId: string, signal?: AbortSignal): Promise<Job>;
  claimShare(shareId: string, req: ClaimShareRequest): Promise<Job>;
  startTrip(jobId: string): Promise<Job>;
  releaseJob(jobId: string, reason: string): Promise<Job>;
  submitPickup(jobId: string, req: PickupJobRequest): Promise<Job>;
  uploadSplitProof(jobId: string, req: SplitProofRequest): Promise<Job>;
  submitHandover(jobId: string, photoKey: string): Promise<Job>;
  confirmDelivery(jobId: string, decision: DecisionBody): Promise<Job>;
  recordSiteOutcome(jobId: string, req: SiteOutcomeRequest): Promise<Job>;
  discardJob(jobId: string, reason: string): Promise<Job>;
  postPositions(jobId: string, positions: Array<{ lat: number; lng: number; accuracyM: number; at: string }>): Promise<void>;
  getLatestPosition(jobId: string): Promise<Job['latestPosition'] | null>;
}

export interface NotificationService {
  list(unreadOnly?: boolean, signal?: AbortSignal): Promise<Notification[]>;
  markRead(notificationId: string): Promise<void>;
  markAllRead(): Promise<void>;
  updatePrefs(prefs: NotificationPrefs): Promise<NotificationPrefs>;
}

export interface ImpactService {
  getPublicSummary(query: ImpactQuery, signal?: AbortSignal): Promise<ImpactSummary>;
  getHungerGap(query: ImpactQuery): Promise<HungerGapArea[]>;
  getFunnel(query: ImpactQuery): Promise<FunnelStats>;
  getLiveMap(query: ImpactQuery): Promise<HotspotArea[]>;
  getMealJourney(query: ImpactQuery): Promise<MealJourney | null>;
  getFestiveCalendar(query: ImpactQuery): Promise<FestiveCalendarDay[]>;
  getRoleImpact(period?: ImpactPeriod): Promise<RoleImpactResponse>;
  getSafetyMetrics(period: ImpactPeriod): Promise<SafetyMetrics>;
  hideMealJourney(listingId: string): Promise<void>;
}

export interface AdminService {
  listOrgs(status?: VerificationStatus): Promise<Organization[]>;
  listDonors(status?: AccountStatus): Promise<Donor[]>;
  setOrgStatus(orgId: string, status: Extract<VerificationStatus, 'VERIFIED' | 'SUSPENDED'>, reason: string): Promise<Organization>;
  setDonorStatus(donorId: string, status: AccountStatus, reason: string): Promise<Donor>;
  getAlerts(): Promise<AuditEntry[]>;
}

export interface ServiceRegistry {
  auth: AuthService;
  listings: ListingService;
  offers: OfferService;
  sites: SiteService;
  jobs: JobService;
  notifications: NotificationService;
  impact: ImpactService;
  admin: AdminService;
}
