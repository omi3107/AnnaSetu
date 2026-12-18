import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { fakeAuth, makeMe } from '../../test/fakeAuth';
import { AuthContext, type AuthValue } from './AuthContext';
import { AvailabilityToggle } from './AvailabilityToggle';
import { RoleSetupPage } from './RoleSetupPage';
import { RoleSwitcher } from './RoleSwitcher';
import { RolesApiContext, type RolesApi, type VolunteerProfile } from './rolesApi';

const PROFILE: VolunteerProfile = {
  userId: 'u1',
  orgId: 'o1',
  vehicle: 'SCOOTER',
  capacityPlates: 40,
  available: false,
  trainingCompletedAt: '2026-12-18T10:00:00Z',
};

function fakeRoles(over: Partial<RolesApi> = {}): RolesApi {
  return {
    onboard: vi.fn(async () => makeMe()),
    volunteer: vi.fn(async () => PROFILE),
    updateVolunteer: vi.fn(async (p) => ({ ...PROFILE, ...p })),
    completeTraining: vi.fn(async () => PROFILE),
    ...over,
  };
}

function renderAt(path: string, auth: AuthValue, api = fakeRoles()) {
  const router = createMemoryRouter(
    [
      { path: '/', element: <RoleSwitcher /> },
      { path: '/roles/:role/:scopeId/setup', element: <RoleSetupPage /> },
      { path: '/welcome/donor', element: <p>donor sign-up</p> },
      { path: '/account', element: <AvailabilityToggle /> },
    ],
    { initialEntries: [path] },
  );
  render(
    <AuthContext.Provider value={auth}>
      <RolesApiContext.Provider value={api}>
        <RouterProvider router={router} />
      </RolesApiContext.Provider>
    </AuthContext.Provider>,
  );
  return { router, api, auth };
}

const ADMIN_AND_SITE = makeMe({
  roles: [
    { role: 'ORG_ADMIN', scopeId: 'o1', status: 'ACTIVE', onboardedAt: 'x' },
    { role: 'SITE_INCHARGE', scopeId: 's1', status: 'ACTIVE', onboardedAt: 'x' },
    { role: 'VOLUNTEER', scopeId: 'o1', status: 'INVITED', onboardedAt: null },
  ],
});

beforeEach(async () => {
  await changeLanguage('en');
});

it('chip shows the active role; held role switches at once (criterion 6)', async () => {
  const auth = fakeAuth({ me: ADMIN_AND_SITE, activeRole: { role: 'ORG_ADMIN', scopeId: 'o1' } });
  renderAt('/', auth);
  const user = userEvent.setup();
  const chip = screen.getByRole('button', { name: 'Org Admin' });
  await user.click(chip);
  await user.click(screen.getByRole('menuitemradio', { name: /Site In-charge/ }));
  expect(auth.switchRole).toHaveBeenCalledWith({ role: 'SITE_INCHARGE', scopeId: 's1' });
});

it('invited role opens its setup; "Become a Donor" shows for non-Donors', async () => {
  const auth = fakeAuth({ me: ADMIN_AND_SITE, activeRole: { role: 'ORG_ADMIN', scopeId: 'o1' } });
  const { router } = renderAt('/', auth);
  const user = userEvent.setup();
  await user.click(screen.getByRole('button', { name: 'Org Admin' }));
  expect(screen.getByRole('menuitem', { name: 'Become a Donor' })).toBeInTheDocument();
  await user.click(screen.getByRole('menuitem', { name: /Volunteer · finish setup/ }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/roles/VOLUNTEER/o1/setup'));
});

it('Volunteer setup: vehicle prefills plates, training, then ACTIVE + switch (criterion 7)', async () => {
  const auth = fakeAuth({ me: ADMIN_AND_SITE });
  const { api, router } = renderAt('/roles/VOLUNTEER/o1/setup', auth);
  const user = userEvent.setup();
  await user.selectOptions(screen.getByLabelText('Vehicle'), 'CAR');
  expect(screen.getByLabelText('Plates you can usually carry')).toHaveValue('150');
  await user.click(screen.getByRole('button', { name: 'Next' }));
  expect(screen.getByText('Wash hands before handling food.')).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: "I've read this" }));
  expect(api.onboard).toHaveBeenCalledWith('VOLUNTEER', 'o1', {
    vehicle: 'CAR',
    capacityPlates: 150,
    trainingCompleted: true,
  });
  await waitFor(() => expect(auth.switchRole).toHaveBeenCalledWith({ role: 'VOLUNTEER', scopeId: 'o1' }));
  expect(auth.reloadMe).toHaveBeenCalled();
  await waitFor(() => expect(router.state.location.pathname).toBe('/'));
});

it('Site In-charge setup asks name and phone', async () => {
  const auth = fakeAuth({ me: makeMe({ name: '' }) });
  const { api } = renderAt('/roles/SITE_INCHARGE/s1/setup', auth);
  const user = userEvent.setup();
  expect(screen.getByRole('button', { name: 'Finish setup' })).toBeDisabled();
  await user.type(screen.getByLabelText('Name'), 'Asha');
  await user.click(screen.getByRole('button', { name: 'Finish setup' }));
  expect(api.onboard).toHaveBeenCalledWith('SITE_INCHARGE', 's1', { name: 'Asha' });
});

it('setup failure says so and keeps the form', async () => {
  const api = fakeRoles({ onboard: vi.fn(async () => Promise.reject(new Error('x'))) });
  renderAt('/roles/SITE_INCHARGE/s1/setup', fakeAuth({ me: makeMe({ name: 'Asha' }) }), api);
  await userEvent.click(screen.getByRole('button', { name: 'Finish setup' }));
  expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't save");
  expect(screen.getByLabelText('Name')).toHaveValue('Asha');
});

it('Availability toggles on', async () => {
  const { api } = renderAt('/account', fakeAuth({ activeRole: { role: 'VOLUNTEER', scopeId: 'o1' } }));
  await userEvent.click(await screen.findByLabelText("I'm available for deliveries"));
  expect(api.updateVolunteer).toHaveBeenCalledWith({ available: true });
  await waitFor(() => expect(screen.getByLabelText("I'm available for deliveries")).toBeChecked());
});
