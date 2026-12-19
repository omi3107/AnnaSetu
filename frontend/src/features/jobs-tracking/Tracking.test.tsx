import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { fakeAuth } from '../../test/fakeAuth';
import { fakeJobsApi, job } from '../../test/jobsFixtures';
import { AuthContext } from '../accounts-roles';
import { JobScreen } from './JobScreen';
import { JobsPage } from './JobsPage';
import { type JobsApi, JobsApiContext } from './jobsApi';
import { ListingTracking } from './TrackingList';

vi.mock('./LiveMap', () => ({
  LiveMap: ({ points }: { points: { id: string; label: string }[] }) => (
    <div data-testid="map">{points.map((p) => p.label).join(',')}</div>
  ),
}));

type Ok = (p: GeolocationPosition) => void;
type Err = (e: GeolocationPositionError) => void;

function fakeGeo() {
  const g = { ok: null as Ok | null, err: null as Err | null, cleared: 0 };
  const geolocation = {
    watchPosition: vi.fn((ok: Ok, err: Err) => {
      g.ok = ok;
      g.err = err;
      return 7;
    }),
    clearWatch: vi.fn(() => {
      g.cleared += 1;
    }),
  };
  Object.defineProperty(navigator, 'geolocation', { value: geolocation, configurable: true });
  const release = vi.fn(async () => undefined);
  const request = vi.fn(async () => ({ release }));
  Object.defineProperty(navigator, 'wakeLock', { value: { request }, configurable: true });
  return { g, geolocation, request, release };
}

function withApi(api: JobsApi, ui: React.ReactNode, role = { role: 'VOLUNTEER' as const, scopeId: 'O1' }) {
  return render(
    <AuthContext.Provider value={fakeAuth({ activeRole: role })}>
      <JobsApiContext.Provider value={api}>{ui}</JobsApiContext.Provider>
    </AuthContext.Provider>,
  );
}

beforeEach(async () => {
  await changeLanguage('en');
});
afterEach(() => vi.useRealTimers());

it('Start trip turns tracking on', async () => {
  fakeGeo();
  const api = fakeJobsApi();
  const changed = vi.fn();
  withApi(api, <JobScreen job={job()} onChanged={changed} />);
  expect(screen.queryByText(/Tracking on/)).not.toBeInTheDocument(); // only after Start trip
  await userEvent.click(screen.getByRole('button', { name: 'Start trip' }));
  expect(api.startTrip).toHaveBeenCalledWith('j1');
  expect(changed).toHaveBeenCalled();
});

it('sends positions every 10 s, keeps the screen awake, stops at Hand-over', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const { g, request, release } = fakeGeo();
  const api = fakeJobsApi();
  const started = job({ tripStartedAt: '2026-12-18T11:40:00Z', leg: 'PICKUP', expectedArrival: '2026-12-18T12:05:00Z' });
  const { rerender } = withApi(api, <JobScreen job={started} onChanged={() => undefined} />);
  expect(screen.getByText(/Tracking on/)).toBeInTheDocument();
  expect(screen.getByText('Expected arrival 17:35')).toBeInTheDocument();
  expect(request).toHaveBeenCalledWith('screen');
  act(() => g.ok!({ coords: { latitude: 28.6, longitude: 77.2, accuracy: 9 }, timestamp: Date.parse('2026-12-18T11:41:00Z') } as never));
  await act(async () => {
    vi.advanceTimersByTime(10_000);
  });
  expect(api.postPositions).toHaveBeenCalledWith('j1', [{ lat: 28.6, lng: 77.2, accuracyM: 9, at: '2026-12-18T11:41:00.000Z' }]);
  rerender(
    <AuthContext.Provider value={fakeAuth({ activeRole: { role: 'VOLUNTEER', scopeId: 'O1' } })}>
      <JobsApiContext.Provider value={api}>
        <JobScreen job={{ ...started, state: 'HANDED_OVER', leg: null }} onChanged={() => undefined} />
      </JobsApiContext.Provider>
    </AuthContext.Provider>,
  );
  expect(g.cleared).toBe(1);
  expect(release).toHaveBeenCalled();
});

it('shows Tracking paused when GPS fails', () => {
  const { g } = fakeGeo();
  withApi(fakeJobsApi(), <JobScreen job={job({ tripStartedAt: 'x', leg: 'PICKUP' })} onChanged={() => undefined} />);
  act(() => g.err!({ code: 1 } as GeolocationPositionError));
  expect(screen.getByRole('alert')).toHaveTextContent('Tracking paused');
});

it('Donor sees the Volunteer on the map with Simulated tag and arrival', async () => {
  const api = fakeJobsApi({
    listingJobs: vi.fn(async () => [
      job({
        simulated: true,
        leg: 'PICKUP',
        expectedArrival: '2026-12-18T12:05:00Z',
        position: { lat: 28.6, lng: 77.2, at: '2026-12-18T11:41:00Z', stale: false },
      }),
    ]),
  });
  withApi(api, <ListingTracking listingId="L1" />, { role: 'DONOR' as never, scopeId: 'd1' });
  expect(await screen.findByTestId('map')).toHaveTextContent('40 Plates');
  expect(screen.getByText(/Simulated/)).toBeInTheDocument();
  expect(screen.getByText('Expected arrival 17:35')).toBeInTheDocument();
});

it('shows waiting, last seen and arrival Caution states', async () => {
  const api = fakeJobsApi({ listingJobs: vi.fn(async () => []) });
  const { unmount } = withApi(api, <ListingTracking listingId="L1" />);
  expect(await screen.findByText('Waiting for Volunteers.')).toBeInTheDocument();
  unmount();
  api.listingJobs = vi.fn(async () => [
    job({ arrivalCaution: true, position: { lat: 1, lng: 2, at: '2026-12-18T11:41:00Z', stale: true } }),
  ]);
  withApi(api, <ListingTracking listingId="L1" />);
  expect(await screen.findByText('Last seen 17:11')).toBeInTheDocument();
  expect(screen.getByRole('note')).toHaveTextContent('serve buffer');
});

it('Site In-charge sees Jobs coming to the Site; no map without a position', async () => {
  const api = fakeJobsApi({ siteJobs: vi.fn(async () => [job()]) });
  withApi(api, <JobsPage />, { role: 'SITE_INCHARGE' as never, scopeId: 'S1' });
  expect(await screen.findByText('Jobs coming to your Site')).toBeInTheDocument();
  expect(await screen.findByText(/40 Plates · Assigned/)).toBeInTheDocument();
  expect(screen.queryByTestId('map')).not.toBeInTheDocument();
  expect(api.siteJobs).toHaveBeenCalledWith('S1');
});
