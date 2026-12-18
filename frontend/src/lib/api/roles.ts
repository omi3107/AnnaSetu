/** Mirrors the Cognito groups / RoleMembership.role (docs/data-model.md). */
export const ROLES = ['DONOR', 'SITE_INCHARGE', 'VOLUNTEER', 'ORG_ADMIN', 'PLATFORM_ADMIN'] as const;
export type Role = (typeof ROLES)[number];

/** The role the user is acting as. `scopeId` is the donorId, siteId or orgId; none for Platform Admin. */
export interface ActiveRole {
  role: Role;
  scopeId?: string;
}

/** Value of the `X-Active-Role` header: `<ROLE>:<scopeId>` (docs/api.md §1, D76). */
export function formatActiveRole({ role, scopeId }: ActiveRole): string {
  return scopeId ? `${role}:${scopeId}` : role;
}
