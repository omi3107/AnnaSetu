import type { ParseKeys } from 'i18next';

export interface NavItem {
  path: string;
  labelKey: ParseKeys;
}

/** Top-level destinations. Becomes role-aware with the accounts-roles tickets (Role switcher). */
export const NAV_ITEMS: readonly NavItem[] = [
  { path: '/', labelKey: 'nav.home' },
  { path: '/list', labelKey: 'nav.speakToList' },
  { path: '/offers', labelKey: 'nav.offers' },
  { path: '/jobs', labelKey: 'nav.jobs' },
  { path: '/site', labelKey: 'nav.site' },
  { path: '/org', labelKey: 'nav.org' },
  { path: '/impact', labelKey: 'nav.impact' },
  { path: '/impact/me', labelKey: 'nav.myImpact' },
  { path: '/notifications', labelKey: 'nav.notifications' },
  { path: '/account', labelKey: 'nav.account' },
];
