import { act, render, screen, waitFor } from '@testing-library/react';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import type { RealtimeClient, ServerEvent } from '../../lib/realtime';
import { fakeAuth } from '../../test/fakeAuth';
import { fakeJobsApi, job } from '../../test/jobsFixtures';
import { AuthContext } from '../accounts-roles';
import { JobsPage } from './JobsPage';
import { type JobsApi, JobsApiContext } from './jobsApi';
import { OrgJobsMap } from './OrgJobsMap';

vi.mock('./LiveMap', () => ({
  LiveMap: ({ points }: { points: { id: string; label: string }[] }) => (
    <div data-testid="map">{points.map((p) => p.label).join(',')}</div>
  ),
}));

const SITE = { siteId: 'S1', name: 'Sector 3 shelter', area: 'Sector 3', location: { lat: 28.65, lng: 77.22 } };

function renderMap(api: JobsApi) {
  return render(
    <JobsApiContext.Provider value={api}>
      <OrgJobsMap orgId="O1" />
    </JobsApiContext.Provider>,
  );
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('shows own Sites on an empty map when no Job is active', async () => {
  const api = fakeJobsApi({ orgActiveJobs: vi.fn(async () => ({ sites: [SITE], items: [] })) });
  renderMap(api);
  expect(await screen.findByText('No active Jobs right now.')).toBeInTheDocument();
  expect(screen.getByTestId('map')).toHaveTextContent('Sector 3 shelter');
  expect(api.orgActiveJobs).toHaveBeenCalledWith('O1');
});

it('shows each Volunteer with leg, Expected Arrival, last seen and Simulated', async () => {
  const moving = job({
    leg: 'DELIVERY',
    state: 'PICKED_UP',
    simulated: true,
    expectedArrival: '2026-12-18T12:10:00Z',
    position: { lat: 28.6, lng: 77.21, at: '2026-12-18T11:50:00Z', stale: true },
  });
  renderMap(fakeJobsApi({ orgActiveJobs: vi.fn(async () => ({ sites: [SITE], items: [moving] })) }));
  expect(await screen.findByText('On the way to the Site')).toBeInTheDocument();
  expect(screen.getByText(/to Sector 3/)).toBeInTheDocument();
  expect(screen.getByText(/Expected/)).toBeInTheDocument();
  expect(screen.getByText(/Last seen/)).toBeInTheDocument();
  expect(screen.getByText('Simulated')).toBeInTheDocument();
  expect(screen.getByTestId('map')).toHaveTextContent('40 Plates');
});

it('Org Admin opens the map from the Jobs page', async () => {
  const api = fakeJobsApi({ orgActiveJobs: vi.fn(async () => ({ sites: [SITE], items: [] })) });
  render(
    <AuthContext.Provider value={fakeAuth({ activeRole: { role: 'ORG_ADMIN', scopeId: 'O1' } })}>
      <JobsApiContext.Provider value={api}>
        <JobsPage />
      </JobsApiContext.Provider>
    </AuthContext.Provider>,
  );
  expect(await screen.findByRole('region', { name: 'Active Jobs' })).toBeInTheDocument();
});

it('tapping a Job opens its detail', async () => {
  const { default: userEvent } = await import('@testing-library/user-event');
  renderMap(fakeJobsApi({ orgActiveJobs: vi.fn(async () => ({ sites: [SITE], items: [job()] })) }));
  const row = await screen.findByRole('button', { name: /to Sector 3/ });
  expect(row).toHaveAttribute('aria-expanded', 'false');
  await userEvent.click(row);
  expect(screen.getByText('Pickup in Connaught Place')).toBeInTheDocument();
});

it('refetches when a listed Job pushes a change (live positions)', async () => {
  const subjects: unknown[] = [];
  const listeners: ((e: ServerEvent) => void)[] = [];
  const client = {
    subscribe: (s: unknown, l: (e: ServerEvent) => void) => {
      subjects.push(s);
      listeners.push(l);
      return () => undefined;
    },
    onStatus: () => () => {},
    getStatus: () => 'open',
  } as unknown as RealtimeClient;
  const api = fakeJobsApi({ orgActiveJobs: vi.fn(async () => ({ sites: [SITE], items: [job({ jobId: 'J9' })] })) });
  render(
    <JobsApiContext.Provider value={api}>
      <OrgJobsMap orgId="O1" client={client} />
    </JobsApiContext.Provider>,
  );
  await waitFor(() => expect(subjects).toContainEqual({ jobId: 'J9' }));
  const before = vi.mocked(api.orgActiveJobs).mock.calls.length;
  await act(async () => listeners.forEach((l) => l({ type: 'job.changed', at: '', data: { jobId: 'J9' } } as ServerEvent)));
  expect(vi.mocked(api.orgActiveJobs).mock.calls.length).toBeGreaterThan(before);
});
