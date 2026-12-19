import type { DonorType, FoodCategory, HoldingState, ImpactPeriod, VehicleType } from '../types';

export const APP_CONFIG = {
  useMockApi: import.meta.env.VITE_USE_MOCK_API !== 'false',
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? '',
  wsUrl: import.meta.env.VITE_WS_URL ?? '',
  mapStyleUrl: import.meta.env.VITE_MAP_STYLE_URL ?? '',
} as const;

export interface DonorTypeOption {
  value: DonorType;
  requiresCatererLicenceAlways: boolean;
  allowsCatererLicenceAlternative: boolean;
}

/** Configurable Donor Types (D45, D15, D70). */
export const DONOR_TYPES: readonly DonorTypeOption[] = [
  { value: 'CATERER', requiresCatererLicenceAlways: false, allowsCatererLicenceAlternative: false },
  { value: 'VENUE', requiresCatererLicenceAlways: false, allowsCatererLicenceAlternative: true },
  { value: 'FUNCTION_ORGANIZER', requiresCatererLicenceAlways: true, allowsCatererLicenceAlternative: true },
  { value: 'RELIGIOUS_PLACE', requiresCatererLicenceAlways: false, allowsCatererLicenceAlternative: true },
  { value: 'PARTY_ORGANIZER', requiresCatererLicenceAlways: false, allowsCatererLicenceAlternative: true },
  { value: 'RESTAURANT_HOTEL', requiresCatererLicenceAlways: false, allowsCatererLicenceAlternative: false },
] as const;

/** Display metadata for Food Categories (D85). Safety rules themselves live in the Python backend. */
export const FOOD_CATEGORIES: readonly { value: FoodCategory; highRisk: boolean }[] = [
  { value: 'GRAVY', highRisk: true },
  { value: 'DAL', highRisk: true },
  { value: 'RICE', highRisk: true },
  { value: 'MILK_SWEET', highRisk: true },
  { value: 'DAIRY', highRisk: true },
  { value: 'MEAT_FISH_EGG', highRisk: true },
  { value: 'CHUTNEY_RAITA', highRisk: true },
  { value: 'CUT_FRUIT_SALAD', highRisk: true },
  { value: 'ROTI_BREAD', highRisk: false },
  { value: 'DRY_SNACK', highRisk: false },
  { value: 'DRY_SWEET', highRisk: false },
  { value: 'PACKAGED', highRisk: false },
  { value: 'OTHER', highRisk: true },
] as const;

export const HOLDING_STATES: readonly HoldingState[] = ['HOT', 'ROOM_TEMP', 'CHILLED'] as const;

/** Default carrying capacities per vehicle to prefill Volunteer onboarding (D88). */
export const VEHICLE_DEFAULTS: Record<VehicleType, number> = {
  SCOOTER: 40,
  CAR: 120,
};

export const IMPACT_CONFIG = {
  gramsPerPlate: 400,
  periods: ['TODAY', 'WEEK', 'WINTER'] as readonly ImpactPeriod[],
  defaultCity: 'delhi',
} as const;

export const DECISION_PRESET_REASONS = [
  'TOO_LITTLE_TIME',
  'CANNOT_REHEAT',
  'LOOKS_SPOILED',
  'DIET_MISMATCH',
  'STORAGE_FULL',
  'OTHER',
] as const;

export const MIN_CLAIM_PLATES = 10;
export const MAX_VOICE_RECORDING_SECONDS = 120;
export const MAX_PHOTOS_PER_LISTING = 5;
