/** Shapes from the backend food safety module (docs/specs/food-safety.md, api.md §4). */
export type Verdict = 'SAFE' | 'CAUTION' | 'UNSAFE';

export interface Reason {
  code: string;
  params: Record<string, unknown>;
}

export interface Assessment {
  verdict: Verdict;
  reasons: Reason[];
  safeUntil: string;
  setBy: string;
  expired: boolean;
  rulesVersion: string;
  assessedAt?: string;
  cookedAt?: string;
  cookedAtAssumed?: boolean;
}

export type DecisionChoice = 'ACCEPT' | 'REJECT';

export interface DecisionBody {
  decision: DecisionChoice;
  reason?: string;
}

export interface FssaiLabelData {
  listingRef: string;
  foods: { name: string; diet: string | null; allergens: string[] }[];
  preparedAt: string;
  preparedAtAssumed: boolean;
  lastConsumptionAt: string;
  rulesVersion: string;
  updatedAfterPickup: boolean;
  source: { name: string | null; area: string | null };
}

/** Preset reject Reasons (spec: Decision Reasons); anything else is free text. */
export const PRESET_REASONS = ['TOO_LITTLE_TIME', 'CANNOT_REHEAT', 'LOOKS_SPOILED', 'DIET_MISMATCH'] as const;
export const MAX_REASON_CHARS = 200;
