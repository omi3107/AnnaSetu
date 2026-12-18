import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';

export type AdminKind = 'donors' | 'orgs';
export type AdminStatus = 'ACTIVE' | 'SUSPENDED' | 'PENDING' | 'VERIFIED';
/** Statuses an admin can set (api.md §12): an Organization never goes back to Pending. */
export const SETTABLE: Record<AdminKind, AdminStatus[]> = {
  donors: ['ACTIVE', 'SUSPENDED'],
  orgs: ['VERIFIED', 'SUSPENDED'],
};
export const STATUSES: Record<AdminKind, AdminStatus[]> = {
  donors: ['ACTIVE', 'SUSPENDED'],
  orgs: ['PENDING', 'VERIFIED', 'SUSPENDED'],
};

export interface AdminRow {
  donorId?: string;
  orgId?: string;
  businessName?: string;
  name?: string;
  fssaiNumber?: string;
  status: AdminStatus;
  statusReason: string | null;
}

export interface AdminApi {
  list(kind: AdminKind, status?: string): Promise<AdminRow[]>;
  setStatus(kind: AdminKind, id: string, status: string, reason?: string): Promise<AdminRow>;
}

export function createAdminApi(client: ApiClient = api): AdminApi {
  return {
    list: async (kind, status) =>
      (await client.get<{ items: AdminRow[] }>(`/admin/${kind}${status ? `?status=${status}` : ''}`)).items,
    setStatus: (kind, id, status, reason) =>
      client.post<AdminRow>(`/admin/${kind}/${encodeURIComponent(id)}/status`, { status, ...(reason ? { reason } : {}) }),
  };
}

export const AdminApiContext = createContext<AdminApi>(createAdminApi());
