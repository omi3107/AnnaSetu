import { createContext } from 'react';
import { api, type ApiClient } from '../../lib/api';
import type { Me } from './types';

export const VEHICLES = { SCOOTER: 40, CAR: 150 } as const; // mirrors config/vehicles.json (D88)
export type Vehicle = keyof typeof VEHICLES;

export interface VolunteerProfile {
  userId: string;
  orgId: string;
  vehicle: Vehicle;
  capacityPlates: number;
  available: boolean;
  trainingCompletedAt: string | null;
}

export type OnboardBody =
  | { vehicle: Vehicle; capacityPlates: number; trainingCompleted: boolean }
  | { name: string; phone?: string };

/** Invited-role onboarding + Volunteer settings; a fake replaces it in tests. */
export interface RolesApi {
  onboard(role: string, scopeId: string, body: OnboardBody): Promise<Me>;
  volunteer(): Promise<VolunteerProfile>;
  updateVolunteer(patch: Partial<Pick<VolunteerProfile, 'available' | 'vehicle' | 'capacityPlates'>>): Promise<VolunteerProfile>;
  completeTraining(): Promise<VolunteerProfile>;
}

export function createRolesApi(client: ApiClient = api): RolesApi {
  return {
    onboard: (role, scopeId, body) =>
      client.post<Me>(`/me/roles/${encodeURIComponent(role)}/${encodeURIComponent(scopeId)}/onboard`, body),
    volunteer: () => client.get<VolunteerProfile>('/volunteers/me'),
    updateVolunteer: (patch) => client.patch<VolunteerProfile>('/volunteers/me', patch),
    completeTraining: () => client.post<VolunteerProfile>('/volunteers/me/training-complete', {}),
  };
}

export const rolesApi = createRolesApi();
export const RolesApiContext = createContext<RolesApi>(rolesApi);
