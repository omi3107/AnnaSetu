import type { ParseKeys } from 'i18next';
import type { IconName } from '../design';
import type { Role } from '../lib/api/roles';

export interface NavItem {
  path: string;
  labelKey: ParseKeys;
  icon: IconName;
}

const item = (path: string, labelKey: ParseKeys, icon: IconName): NavItem => ({ path, labelKey, icon });

const HOME = item('/', 'nav.home', 'home');
const ALERTS = item('/notifications', 'nav.notifications', 'bell');
const ACCOUNT = item('/account', 'nav.account', 'user');
const IMPACT = item('/impact', 'nav.impact', 'impact');
const MY_IMPACT = item('/impact/me', 'nav.myImpact', 'impact');

/** 3–5 destinations per active role (design.md §4.3). */
const BY_ROLE: Record<Role, readonly NavItem[]> = {
  DONOR: [HOME, MY_IMPACT, ALERTS, ACCOUNT],
  SITE_INCHARGE: [item('/site', 'nav.site', 'site'), item('/offers', 'nav.offers', 'offers'), item('/jobs', 'nav.deliveries', 'jobs'), ALERTS, ACCOUNT],
  VOLUNTEER: [item('/jobs', 'nav.jobs', 'jobs'), MY_IMPACT, ALERTS, ACCOUNT],
  ORG_ADMIN: [item('/org', 'nav.org', 'org'), IMPACT, ALERTS, ACCOUNT],
  PLATFORM_ADMIN: [item('/admin', 'nav.admin', 'admin'), IMPACT, ALERTS, ACCOUNT],
};

export function navFor(role: Role | undefined): readonly NavItem[] {
  return role ? BY_ROLE[role] : [HOME, IMPACT, ACCOUNT];
}

/** The Donor's main job floats above the bar on these screens. */
export const LIST_FOOD = item('/list', 'nav.speakToList', 'plus');
export const LIST_FOOD_PATHS: readonly string[] = ['/', '/impact/me'];
