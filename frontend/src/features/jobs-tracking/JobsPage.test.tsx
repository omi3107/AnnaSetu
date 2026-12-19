import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { ConflictError, ForbiddenError } from '../../lib/api';
import { fakeAuth } from '../../test/fakeAuth';
import { AuthContext, RolesApiContext, type RolesApi } from '../accounts-roles';
import { JobsPage } from './JobsPage';
import { type JobsApi, JobsApiContext } from './jobsApi';
import { fakeJobsApi, job, openShare, shares } from '../../test/jobsFixtures';

const rolesApi = { completeTraining: vi.fn(async () => ({})) } as unknown as RolesApi;
rolesApi.volunteer = vi.fn(async () => ({ available: true }) as never);

function renderPage(api: JobsApi, role = { role: 'VOLUNTEER' as const, scopeId: 'O1' }) {
  return render(
    <AuthContext.Provider value={fakeAuth({ activeRole: role })}>
      <RolesApiContext.Provider value={rolesApi}>
        <JobsApiContext.Provider value={api}>
          <JobsPage />
        </JobsApiContext.Provider>
      </RolesApiContext.Provider>
    </AuthContext.Provider>,
  );
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('asks for the Volunteer role', () => {
  renderPage(fakeJobsApi(), { role: 'DONOR' as never, scopeId: 'd1' });
  expect(screen.getByText(/Volunteer role/)).toBeInTheDocument();
});

it('tells an unavailable Volunteer to turn on', async () => {
  renderPage(fakeJobsApi({ openShares: vi.fn(async () => shares({ available: false, items: [] })) }));
  expect(await screen.findByText('Turn on Availability to get Jobs.')).toBeInTheDocument();
});

it('shows the empty state', async () => {
  renderPage(fakeJobsApi({ openShares: vi.fn(async () => shares({ items: [] })) }));
  expect(await screen.findByText('No Jobs near you now.')).toBeInTheDocument();
});

it('lists open Shares with areas and unclaimed Plates, no address', async () => {
  renderPage(fakeJobsApi());
  expect(await screen.findByText('Connaught Place → Sector 3')).toBeInTheDocument();
  expect(screen.getByText('150 Plates need carrying')).toBeInTheDocument();
  expect(screen.queryByText(/shelter/)).not.toBeInTheDocument();
});

it('claims prefilled from the profile and opens the Job with the exact Site', async () => {
  const api = fakeJobsApi();
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Claim' }));
  expect(screen.getByRole('spinbutton')).toHaveValue(40);
  await userEvent.click(screen.getByRole('button', { name: 'Claim 40 Plates' }));
  expect(api.claim).toHaveBeenCalledWith('s1', 40);
  expect(await screen.findByText("Deliver to Women's shelter")).toBeInTheDocument();
});

it('blocks a Claim under the minimum, and forces all when fewer than 10 left', async () => {
  const api = fakeJobsApi({ openShares: vi.fn(async () => shares({ items: [openShare({ platesUnclaimed: 8 })] })) });
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Claim' }));
  expect(screen.getByRole('spinbutton')).toHaveValue(8);
  await userEvent.clear(screen.getByRole('spinbutton'));
  await userEvent.type(screen.getByRole('spinbutton'), '5');
  expect(screen.getByRole('alert')).toHaveTextContent('Only 8 Plates left');
  expect(screen.getByRole('button', { name: 'Claim 5 Plates' })).toBeDisabled();
});

it('says someone took the Plates on a lost race', async () => {
  const api = fakeJobsApi({
    claim: vi.fn().mockRejectedValue(new ConflictError({ status: 409, code: 'PLATES_ALREADY_CLAIMED', message: 'x' })),
  });
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Claim' }));
  await userEvent.click(screen.getByRole('button', { name: 'Claim 40 Plates' }));
  expect(await screen.findByText(/Someone took these Plates/)).toBeInTheDocument();
});

it('shows training before the first Claim', async () => {
  const api = fakeJobsApi({ openShares: vi.fn(async () => shares({ trainingCompleted: false })) });
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Claim' }));
  await userEvent.click(screen.getByRole('button', { name: /read/i }));
  expect(rolesApi.completeTraining).toHaveBeenCalled();
});

it('shows training when the server says 403 TRAINING_REQUIRED', async () => {
  const api = fakeJobsApi({
    claim: vi.fn().mockRejectedValue(new ForbiddenError({ status: 403, code: 'TRAINING_REQUIRED', message: 'x' })),
  });
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Claim' }));
  await userEvent.click(screen.getByRole('button', { name: 'Claim 40 Plates' }));
  expect(await screen.findByRole('button', { name: /read/i })).toBeInTheDocument();
});

it('drops out with a Reason', async () => {
  const api = fakeJobsApi({ myJobs: vi.fn(async () => [job()]) });
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Drop out' }));
  await userEvent.type(screen.getByLabelText('Why are you dropping out?'), 'Rain');
  await userEvent.click(screen.getByRole('button', { name: 'Drop out and free my Plates' }));
  expect(api.release).toHaveBeenCalledWith('j1', 'Rain');
});
