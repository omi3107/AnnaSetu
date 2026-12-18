/** Draft Listing shapes from the backend (docs/api.md §3, docs/data-model.md §2.2). */
import type { Assessment } from '../food-safety';

export type HoldingState = 'HOT' | 'ROOM_TEMP' | 'CHILLED';
export type Diet = 'VEG' | 'NON_VEG' | 'JAIN';

/** Food Categories from Safety Rules v1 (backend `config/safety_rules_v1.json`). */
export const FOOD_CATEGORIES = [
  'DAL',
  'RICE',
  'GRAVY',
  'ROTI_BREAD',
  'MEAT_FISH_EGG',
  'DAIRY',
  'MILK_SWEET',
  'DRY_SWEET',
  'DRY_SNACK',
  'CHUTNEY_RAITA',
  'CUT_FRUIT_SALAD',
  'PACKAGED',
  'OTHER',
] as const;
export const HOLDING_STATES: HoldingState[] = ['HOT', 'ROOM_TEMP', 'CHILLED'];
export const DIETS: Diet[] = ['VEG', 'NON_VEG', 'JAIN'];
export const MAX_PHOTOS = 5;

export interface Dish {
  dishId?: string;
  name: string;
  foodCategories: string[];
  holdingState?: HoldingState | null;
  diet?: Diet | null;
  allergens: string[];
  indivisible: boolean;
}

export interface Address {
  text: string;
  lat: number;
  lng: number;
  area: string;
  city: string;
}

export interface CatererLicence {
  name: string;
  fssaiNumber: string;
}

export interface Listing {
  listingId: string;
  state: string;
  plates?: number | null;
  originalQuantity?: { value: number; unit: string };
  cookedAt?: string | null;
  cookedAtUnknown?: boolean | null;
  holdingState?: HoldingState | null;
  servedOrDisplayed?: boolean | null;
  pickupAddress?: Address;
  pickupWindow?: { start: string; end: string };
  photoKeys: string[];
  catererLicence?: CatererLicence;
  dishes: Dish[];
  fieldSources?: Record<string, 'AI' | 'DONOR'>;
  intake?: Intake;
  expiresAt?: string;
}

export type IntakeStatus = 'CAPTURING' | 'PROCESSING' | 'ASKING' | 'REVIEW' | 'ERROR';

/** Speak-to-List state on a draft (`GET /listings/{id}` polling fallback). */
export interface Intake {
  status: IntakeStatus;
  stage?: 'TRANSCRIBING' | 'EXTRACTING';
  round: number;
  detectedLanguage?: 'hi' | 'en';
  turns: { at: string; text?: string; transcript?: string; question?: string }[];
  question?: { text: string; round: number; audioUrl?: string };
  flagged?: string[];
  gaps?: string[];
  error?: { stage: 'TRANSCRIBING' | 'EXTRACTING' };
}

export interface Problem {
  field: string;
  code: string;
}

/** What `GET` / `PATCH /listings/{id}` return for a draft. */
export interface DraftReview {
  listing: Listing;
  preview: Assessment | null;
  problems: Problem[];
}

type Editable = Omit<Listing, 'listingId' | 'state' | 'fieldSources' | 'expiresAt'>;
/** Fields to save; `null` clears one (`PATCH /listings/{id}`). */
export type DraftPatch = { [K in keyof Editable]?: Editable[K] | null };
