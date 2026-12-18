import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { fakeAuth, makeMe } from '../../test/fakeAuth';
import { AdminApiContext, type AdminApi, type AdminRow } from './adminApi';
import { AdminPage } from './AdminPage';
import { AuthContext } from './AuthContext';
import { SuspendedBanner } from './SuspendedBanner';

const DONORS: AdminRow[] = [
  { donorId: 'd1', businessName: 'Sharma', fssaiNumber: '12345678901234', status: 'ACTIVE', statusReason: null },
];

function fakeAdmin(): AdminApi {
  return {
    list: vi.fn(async (kind) => (kind === 'donors' ? DONORS : [])),
    setStatus: vi.fn(async () => ({ ...DONORS[0]!, status: 'SUSPENDED' as const, statusReason: 'x' })),
  };
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('lists, filters and suspends with a required Reason', async () => {
  const api = fakeAdmin();
  render(
    <AdminApiContext.Provider value={api}>
      <AdminPage />
    </AdminApiContext.Provider>,
  );
  const user = userEvent.setup();
  expect(await screen.findByText('Sharma')).toBeInTheDocument();
  await user.selectOptions(screen.getByLabelText('Status'), 'SUSPENDED');
  await waitFor(() => expect(api.list).toHaveBeenLastCalledWith('donors', 'SUSPENDED'));
  await user.selectOptions(screen.getByLabelText('Status'), '');
  await user.click(await screen.findByRole('button', { name: 'Change status' }));
  const sheet = screen.getByRole('dialog');
  await user.selectOptions(within(sheet).getByLabelText('New status'), 'SUSPENDED');
  expect(within(sheet).getByRole('button', { name: 'Save' })).toBeDisabled();
  await user.type(within(sheet).getByLabelText(/Reason/), 'Spoiled food');
  await user.click(within(sheet).getByRole('button', { name: 'Save' }));
  expect(api.setStatus).toHaveBeenCalledWith('donors', 'd1', 'SUSPENDED', 'Spoiled food');
});

it('Organizations tab loads its list', async () => {
  const api = fakeAdmin();
  render(
    <AdminApiContext.Provider value={api}>
      <AdminPage />
    </AdminApiContext.Provider>,
  );
  await userEvent.click(screen.getByRole('tab', { name: 'Organizations' }));
  expect(await screen.findByText('Nothing here.')).toBeInTheDocument();
  expect(api.list).toHaveBeenLastCalledWith('orgs', undefined);
});

it('suspended Donor sees the banner with the Reason (criterion 10)', () => {
  const me = makeMe({
    roles: [{ role: 'DONOR', scopeId: 'd1', status: 'ACTIVE', onboardedAt: 'x', suspended: true, statusReason: 'Spoiled food' }],
  });
  render(
    <AuthContext.Provider value={fakeAuth({ me })}>
      <MemoryRouter>
        <SuspendedBanner />
      </MemoryRouter>
    </AuthContext.Provider>,
  );
  expect(screen.getByRole('alert')).toHaveTextContent('This role is suspended. You can finish running jobs');
  expect(screen.getByRole('alert')).toHaveTextContent('Reason: Spoiled food');
});
