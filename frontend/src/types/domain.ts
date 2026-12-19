import type { Role } from '../lib/api/roles';

export type LanguageCode = 'hi' | 'en';

export type DonorType =
  | 'CATERER'
  | 'VENUE'
  | 'FUNCTION_ORGANIZER'
  | 'RELIGIOUS_PLACE'
  | 'PARTY_ORGANIZER'
  | 'RESTAURANT_HOTEL';

export type VerificationStatus = 'PENDING' | 'VERIFIED' | 'SUSPENDED';
export type AccountStatus = 'ACTIVE' | 'SUSPENDED';
export type RoleMembershipStatus = 'INVITED' | 'ACTIVE' | 'SUSPENDED' | 'REMOVED';
export type VehicleType = 'SCOOTER' | 'CAR';

export type Diet = 'VEG' | 'NON_VEG' | 'JAIN';

export type FoodCategory =
  | 'GRAVY'
  | 'DAL'
  | 'RICE'
  | 'MILK_SWEET'
  | 'DAIRY'
  | 'MEAT_FISH_EGG'
  | 'CHUTNEY_RAITA'
  | 'CUT_FRUIT_SALAD'
  | 'ROTI_BREAD'
  | 'DRY_SNACK'
  | 'DRY_SWEET'
  | 'PACKAGED'
  | 'OTHER';

export type HoldingState = 'HOT' | 'ROOM_TEMP' | 'CHILLED';

export type VerdictLevel = 'SAFE' | 'CAUTION' | 'UNSAFE';

export type ListingState = 'DRAFT' | 'OPEN' | 'PARTLY_MATCHED' | 'MATCHED' | 'CLOSED' | 'WITHDRAWN';
export type ShareState = 'OFFERED' | 'ACCEPTED' | 'REJECTED' | 'TIMED_OUT' | 'WITHDRAWN' | 'CANCELLED' | 'COMPLETED';
export type JobState =
  | 'ASSIGNED'
  | 'PICKED_UP'
  | 'HANDED_OVER'
  | 'DELIVERED'
  | 'REJECTED_AT_PICKUP'
  | 'DISCARDED'
  | 'CANCELLED';

export type SiteOutcome = 'SERVED' | 'DISCARDED';
export type DecisionAction = 'ACCEPT' | 'REJECT';
export type IntakeStatus = 'CAPTURING' | 'PROCESSING' | 'ASKING' | 'REVIEW';
export type VoiceUiState = 'IDLE' | 'RECORDING' | 'UPLOADING' | 'TRANSCRIBING' | 'DONE' | 'ERROR';

export interface NotificationPrefs {
  email: boolean;
  push: boolean;
}

export interface RoleMembership {
  role: Role;
  scopeId?: string;
  scopeName?: string;
  status: RoleMembershipStatus;
  onboardedAt?: string;
}

export interface User {
  userId: string;
  name: string;
  email: string;
  phone?: string;
  preferredLanguage: LanguageCode;
  notificationPrefs: NotificationPrefs;
  lastActiveRole?: string;
  memberships: RoleMembership[];
  createdAt: string;
}

export interface GeoLocation {
  lat: number;
  lng: number;
}

export interface PickupAddress {
  text: string;
  lat: number;
  lng: number;
  area: string;
  city: string;
}

export interface LicensedCaterer {
  name: string;
  fssaiNumber: string;
}

export interface Donor {
  donorId: string;
  donorType: DonorType;
  businessName: string;
  fssaiNumber?: string;
  licensedCaterer?: LicensedCaterer;
  pickupAddress: PickupAddress;
  termsAcceptedAt: string;
  termsVersion: string;
  status: AccountStatus;
  statusReason?: string;
  reliabilityScore: number;
}

export interface Organization {
  orgId: string;
  name: string;
  orgType: string;
  verificationStatus: VerificationStatus;
  fssaiNumber: string;
  fssaiExpiry: string;
  darpanId?: string;
  pan?: string;
  registrationNo?: string;
  facilities: {
    transport: boolean;
    storage: boolean;
    reheating: boolean;
  };
  city: string;
}

export interface MealService {
  mealServiceId: string;
  name: string;
  start: string; // HH:mm IST
  end: string; // HH:mm IST (may cross midnight, e.g. 19:00-01:00)
}

export interface HeadcountSummary {
  siteId: string;
  date: string; // YYYY-MM-DD IST
  mealServiceId: string;
  mealServiceName: string;
  start: string;
  end: string;
  headcount?: number;
  platesReceived: number;
  need: number;
  estimated: boolean;
  yesterdayHeadcount?: number;
}

export interface Site {
  siteId: string;
  orgId: string;
  name: string;
  area: string;
  city: string;
  location: GeoLocation;
  exactAddress?: string; // Omitted per D27 for Sensitive Sites until Assigned
  sensitive: boolean;
  purpose: string;
  capacity: number;
  diets: Diet[];
  canReheat: boolean;
  storagePlates: number;
  mealServices: MealService[];
  offersPausedUntil?: string;
  reliabilityScore: number;
  source: string;
  headcounts?: HeadcountSummary[];
}

export interface VolunteerProfile {
  userId: string;
  name: string;
  orgId: string;
  vehicle: VehicleType;
  capacityPlates: number;
  available: boolean;
  trainingCompletedAt?: string;
  reliabilityScore: number;
  activeJobId?: string;
}

export interface SafetyReason {
  code: string;
  params: Record<string, string | number>;
}

export interface SafetyVerdict {
  verdict: VerdictLevel;
  reasons: SafetyReason[];
  safeUntil: string;
  setByDish?: string;
  expired: boolean;
  rulesVersion: string;
  assessedAt: string;
}

export interface FssaiLabel {
  foodNames: string[];
  sourceName: string;
  sourceArea: string;
  fssaiNumber?: string;
  preparedAt: string;
  preparedAtAssumed: boolean;
  consumeBy: string;
  diets: Diet[];
  allergens: string[];
  listingRef: string;
  updatedAfterPickup?: boolean;
}

export interface Dish {
  dishId: string;
  listingId: string;
  name: string;
  foodCategories: FoodCategory[];
  holdingState: HoldingState | null;
  diet: Diet;
  allergens: string[];
  indivisible: boolean;
  plates?: number;
}

export interface VoiceTurn {
  turnNo: number;
  speaker: 'DONOR' | 'SYSTEM';
  audioKey?: string;
  audioUrl?: string;
  transcript?: string;
  questionText?: string;
  language: string;
  at: string;
}

export interface ListingIntake {
  status: IntakeStatus;
  round: number;
  detectedLanguage?: string;
  turns: VoiceTurn[];
  pendingQuestion?: {
    questionText: string;
    audioUrl?: string;
    targetFields: string[];
    round: number;
  };
}

export interface MatchReason {
  distanceKm: number;
  travelMin: number;
  need: number;
  marginMin: number;
  estimatedNeed?: boolean;
}

export interface ShareDishAllocation {
  dishId: string;
  name: string;
  plates: number;
  ratio: number;
  indivisible: boolean;
}

export interface Share {
  shareId: string;
  listingId: string;
  siteId: string;
  siteName: string;
  siteArea: string;
  sensitiveSite: boolean;
  orgId: string;
  state: ShareState;
  platesOffered: number;
  platesAccepted: number;
  platesUnclaimed: number;
  dishes: ShareDishAllocation[];
  matchScore: number;
  matchReason: MatchReason;
  caution: boolean;
  isTopUp: boolean;
  offeredAt: string;
  replyBy: string;
  decidedBy?: string;
  decidedAt?: string;
  reason?: string;
}

export interface Offer extends Share {
  donorArea: string;
  donorType: DonorType;
  photoUrls: string[];
  verdict: VerdictLevel;
  reasons: SafetyReason[];
  safeUntil: string;
  expired: boolean;
  expectedArrival: string;
  mealServiceName?: string;
}

export interface PickupChecklist {
  looksOk: boolean;
  smellsOk: boolean;
  containersCleanCovered: boolean;
  dietsKeptApart: boolean;
  fssaiLabelPresent: boolean;
}

export interface Job {
  jobId: string;
  shareId: string;
  listingId: string;
  siteId: string;
  siteName: string;
  siteArea: string;
  sensitiveSite: boolean;
  orgId: string;
  volunteerId?: string;
  volunteerName?: string;
  state: JobState;
  plates: number;
  platesActual?: number;
  dishes: ShareDishAllocation[];
  pickupArea: string;
  pickupAddress?: PickupAddress;
  siteAddress?: string; // Exact address only per D27 (after Assigned)
  siteLocation?: GeoLocation;
  verdict: VerdictLevel;
  reasons: SafetyReason[];
  safeUntil: string;
  expired: boolean;
  holdingState: HoldingState;
  checklist?: PickupChecklist;
  checklistReasons?: SafetyReason[];
  splitDuty: boolean;
  splitRatioPercent?: number;
  splitProofKey?: string;
  splitProofUrl?: string;
  splitBy?: string;
  cannotPhotographReason?: string;
  handoverPhotoKey?: string;
  handoverPhotoUrl?: string;
  tripStartedAt?: string;
  expectedArrival?: string;
  arrivalCaution?: boolean;
  siteOutcome?: SiteOutcome | null;
  siteOutcomeReason?: string;
  deliveredAt?: string;
  deliveredWithinSafeTime?: boolean;
  simulated?: boolean;
  latestPosition?: {
    lat: number;
    lng: number;
    at: string;
    etaMin?: number;
    simulated?: boolean;
  };
  version: number;
}

export interface Listing {
  listingId: string;
  donorId: string;
  donorName?: string;
  donorType?: DonorType;
  state: ListingState;
  plates: number;
  originalQuantity?: {
    value: number;
    unit: string;
  };
  cookedAt?: string;
  cookedAtUnknown: boolean;
  holdingState: HoldingState | null;
  servedOrDisplayed?: boolean;
  pickupAddress: PickupAddress;
  pickupWindow: {
    start: string;
    end: string;
  };
  photoKeys: string[];
  photoUrls?: string[];
  dishes: Dish[];
  verdict: VerdictLevel;
  reasons: SafetyReason[];
  safeUntil: string;
  assessedAt: string;
  rulesVersion: string;
  expired: boolean;
  shortenedAtPickup?: {
    previousSafeUntil: string;
    newSafeUntil: string;
  };
  fssaiLabel?: FssaiLabel;
  aiExtraction?: {
    model: string;
    fallbackUsed: boolean;
    confidence: Record<string, number>;
  };
  intake?: ListingIntake;
  fieldSources?: Record<string, 'AI' | 'DONOR'>;
  catererLicence?: string;
  journeyHidden?: boolean;
  discardedPlates: number;
  shares: Share[];
  jobs: Job[];
  createdAt: string;
  confirmedAt?: string;
  closedAt?: string;
  version: number;
}

export interface AuditEntry {
  entryId: string;
  listingId: string;
  at: string;
  entity: 'LISTING' | 'SHARE' | 'JOB' | 'SITE';
  entityId: string;
  action: string;
  fromState?: string;
  toState?: string;
  actorUserId: string;
  actorRole: string;
  decision?: DecisionAction | null;
  reason?: string;
  verdict?: VerdictLevel;
  safeUntil?: string;
  rulesVersion?: string;
  plates?: number;
  holdingState?: HoldingState;
  area?: string;
}

export interface Notification {
  notificationId: string;
  userId: string;
  at: string;
  type: string;
  titleKey: string;
  bodyKey: string;
  params: Record<string, string | number>;
  listingId?: string;
  entityId?: string;
  readAt?: string;
  closedAt?: string;
  closedBy?: string;
  actionNeeded: boolean;
  deepLink: string;
}

export type ImpactPeriod = 'TODAY' | 'WEEK' | 'WINTER';

export interface ImpactSummary {
  city: string;
  period: ImpactPeriod;
  mealsServed: number;
  estimatedKg: number;
  percentWithinSafeTime: number;
  activeListingsCount: number;
  updatedAt: string;
}

export interface HungerGapArea {
  area: string;
  mealServiceName: string;
  headcount: number;
  platesReceived: number;
  percentClosed: number;
}

export interface FunnelStats {
  platesListed: number;
  platesDelivered: number;
  platesServed: number;
  platesDiscarded: number;
  platesOutcomeNotRecorded: number;
}

export interface HotspotArea {
  area: string;
  lat: number;
  lng: number;
  mealsServed: number;
  estimatedKg: number;
}

export interface MealJourneyStep {
  step: 'COOKED' | 'LISTED' | 'ACCEPTED' | 'PICKED_UP' | 'DELIVERED' | 'SERVED';
  at: string;
  label: string;
}

export interface MealJourney {
  listingId: string;
  donorType: DonorType;
  pickupArea: string;
  siteArea: string;
  pickupCoords: GeoLocation;
  siteCoords: GeoLocation;
  routeCoords: GeoLocation[];
  plates: number;
  estimatedKg: number;
  foodPhotoUrl?: string;
  timeToPlateMin: number;
  steps: MealJourneyStep[];
  hidden?: boolean;
}

export interface FestiveCalendarDay {
  date: string; // YYYY-MM-DD
  mealsServed: number;
  festivalLabel?: string;
}

export interface SafetyMetrics {
  verdictCounts: Record<VerdictLevel, number>;
  unsafeOrExpiredAccepted: Array<{
    listingId: string;
    at: string;
    actorRole: string;
    reason: string;
    verdict: VerdictLevel;
  }>;
  rejectionsByReason: Array<{ code: string; count: number }>;
  discardsByReason: Array<{ code: string; count: number }>;
  outcomeNotRecordedCount: number;
  fairnessByArea: Array<{ area: string; platesPerHeadcount: number }>;
}

export interface OrgOverview {
  org: Organization;
  sites: Site[];
  volunteers: VolunteerProfile[];
  activeJobs: Job[];
  pendingOffers: Offer[];
  escalationsAndDecisions: AuditEntry[];
  impact: {
    mealsServed: number;
    estimatedKg: number;
    deliveriesCount: number;
  };
}
