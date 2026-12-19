import type { Role } from '../lib/api/roles';
import type {
  DecisionAction,
  Diet,
  Dish,
  Donor,
  DonorType,
  FoodCategory,
  HoldingState,
  ImpactPeriod,
  LanguageCode,
  LicensedCaterer,
  Listing,
  MealService,
  NotificationPrefs,
  PickupAddress,
  PickupChecklist,
  SiteOutcome,
  User,
  VehicleType,
} from './domain';

export interface DecisionBody {
  decision: DecisionAction;
  reason?: string;
}

export interface SignInSendCodeRequest {
  email: string;
}

export interface SignInVerifyCodeRequest {
  email: string;
  code: string;
}

export interface AuthSessionResponse {
  token: string;
  user: User;
  expiresAt: string;
}

export interface UpdateProfileRequest {
  name?: string;
  phone?: string;
  preferredLanguage?: LanguageCode;
}

export interface DonorSignUpRequest {
  donorType: DonorType;
  businessName: string;
  fssaiNumber?: string;
  licensedCaterer?: LicensedCaterer;
  pickupAddress: PickupAddress;
  termsVersion: string;
}

export interface RoleOnboardRequest {
  role: Role;
  scopeId: string;
  name?: string;
  phone?: string;
  vehicle?: VehicleType;
  capacityPlates?: number;
  trainingAccepted?: boolean;
}

export interface UploadPresignRequest {
  kind: 'AUDIO' | 'PHOTO' | 'SPLIT_PROOF' | 'HANDOVER';
  listingId?: string;
  jobId?: string;
  contentType: string;
}

export interface UploadPresignResponse {
  key: string;
  url: string;
  expiresAt: string;
}

export interface PatchListingRequest {
  plates?: number;
  originalQuantity?: { value: number; unit: string };
  cookedAt?: string | null;
  cookedAtUnknown?: boolean;
  holdingState?: HoldingState | null;
  servedOrDisplayed?: boolean;
  pickupAddress?: PickupAddress;
  pickupWindow?: { start: string; end: string };
  photoKeys?: string[];
  catererLicence?: string;
  dishes?: Array<{
    dishId?: string;
    name: string;
    foodCategories: FoodCategory[];
    holdingState: HoldingState | null;
    diet: Diet;
    allergens: string[];
    indivisible: boolean;
    plates?: number;
  }>;
  editedFields?: string[];
}

export interface VoiceTurnRequest {
  audioKey?: string;
  text?: string;
}

export interface RemainderActionRequest {
  action: 'KEEP_TRYING' | 'DISCARD';
  reason?: string;
}

export interface AcceptShareRequest extends DecisionBody {
  plates?: number;
}

export interface ClaimShareRequest {
  plates: number;
}

export interface PickupJobRequest extends DecisionBody {
  checklist: PickupChecklist;
  platesActual: number;
  holdingState: HoldingState;
}

export interface SplitProofRequest {
  photoKey?: string;
  dishId: string;
  cannotPhotograph?: string;
}

export interface SiteOutcomeRequest {
  outcome: SiteOutcome;
  reason?: string;
}

export interface UpdateSiteRequest {
  storagePlates?: number;
  mealServices?: MealService[];
  diets?: Diet[];
  canReheat?: boolean;
  sensitive?: boolean;
  exactAddress?: string;
}

export interface UpdateVolunteerRequest {
  available?: boolean;
  vehicle?: VehicleType;
  capacityPlates?: number;
}

export interface ImpactQuery {
  city?: string;
  period: ImpactPeriod;
}

export interface RoleImpactResponse {
  scope: 'DONOR' | 'SITE' | 'ORG' | 'VOLUNTEER' | 'PLATFORM';
  mealsServed: number;
  estimatedKg: number;
  listingsCount?: number;
  recentOutcomes?: Array<{
    listingId: string;
    createdAt: string;
    plates: number;
    platesDelivered: number;
    platesServed: number;
    platesDiscarded: number;
    verdict: Listing['verdict'];
  }>;
  perSite?: Array<{
    siteId: string;
    siteName: string;
    mealServiceName: string;
    headcount: number;
    platesReceived: number;
  }>;
}

export interface PaginatedResponse<T> {
  items: T[];
  nextCursor?: string;
}

export interface TermsDocument {
  version: string;
  title: string;
  clauses: string[];
  updatedAt: string;
}

export type { Donor, Dish, NotificationPrefs };
