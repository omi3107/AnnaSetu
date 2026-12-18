import type { Language } from '../../i18n';
import type { Role } from '../../lib/api/roles';

export type MembershipStatus = 'INVITED' | 'ACTIVE' | 'SUSPENDED';

export interface RoleMembership {
  role: Role;
  scopeId: string | null;
  status: MembershipStatus;
  onboardedAt: string | null;
  /** Set when this role's Donor or Organization is suspended (D91). */
  suspended?: boolean;
  statusReason?: string | null;
}

/** `GET /me` (api.md §2). */
export interface Me {
  userId: string;
  email: string | null;
  name: string;
  phone: string | null;
  preferredLanguage: Language;
  notificationPrefs: { email: boolean; push: boolean };
  lastActiveRole: string | null;
  roles: RoleMembership[];
  version: number;
}

export type MePatch = Partial<Pick<Me, 'name' | 'phone' | 'preferredLanguage' | 'lastActiveRole'>>;
