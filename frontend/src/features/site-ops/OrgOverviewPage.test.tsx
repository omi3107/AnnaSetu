import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { fakeAuth } from '../../test/fakeAuth';
import { AuthContext } from '../accounts-roles';
import { OrgOverviewPage } from './OrgOverviewPage';
import { type OrgOverview, type SiteApi, SiteApiContext } from './siteApi';
import { fakeSiteApi, siteView } from '../../test/siteOps';

vi.mock('../jobs-tracking/OrgJobsMap', () => ({ OrgJobsMap: ({ orgId }: { orgId: string }) => <div>map of {orgId}</div> }));

const dinner = siteView().today[0]!;

function overview(over: Partial<OrgOverview> = {}): OrgOverview {
  return {
    orgId: 'O1',
    sites: [
      {
        siteId: 'S1',
        name: 'Seelampur Site 1',
        area: 'Seelampur',
        sensitive: false,
        paused: false,
        offersPausedUntil: null,
        today: [dinner],
        next: dinner,
        pendingOffers: 0,
        gaps: { missingHeadcount: false, unansweredOffers: false },
      },
      {
        siteId: 'S2',
        name: 'Shahdara Site 2',
        area: 'Shahdara',
        sensitive: true,
        paused: true,
        offersPausedUntil: '2026-12-19T13:30:00Z',
        today: [{ ...dinner, headcount: null, need: 70, estimated: true }],
        next: { ...dinner, headcount: null, need: 70, estimated: true },
        pendingOffers: 1,
        gaps: { missingHeadcount: true, unansweredOffers: true },
      },
    ],
    volunteers: [
      { userId: 'u-a', name: 'Arjun', vehicle: 'SCOOTER', status: 'ON_JOB' },
      { userId: 'u-b', name: null, vehicle: 'CAR', status: 'AVAILABLE' },
    ],
    activeJobs: 1,
    feed: [
      {
        notificationId: 'N1',
        type: 'JOB_DISCARDED',
        at: '2026-12-18T11:00:00Z',
        role: 'ORG_ADMIN',
        params: {},
        actionNeeded: false,
        deepLink: '/jobs',
      },
    ],
    ...over,
  };
}

function renderPage(api: SiteApi, role = { role: 'ORG_ADMIN', scopeId: 'O1' }) {
  return render(
    <AuthContext.Provider value={fakeAuth({ activeRole: role as never })}>
      <SiteApiContext.Provider value={api}>
        <MemoryRouter>
          <OrgOverviewPage />
        </MemoryRouter>
      </SiteApiContext.Provider>
    </AuthContext.Provider>,
  );
}

function apiWith(data: OrgOverview): SiteApi {
  return { ...fakeSiteApi(), overview: vi.fn(async () => data) };
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('shows Sites with Need, pause and gaps, Volunteers, the jobs map and the feed', async () => {
  const api = apiWith(overview());
  renderPage(api);
  const s2 = await screen.findByRole('listitem', { name: 'Shahdara Site 2' });
  expect(s2).toHaveClass('so-gap');
  expect(within(s2).getByText('Headcount missing')).toBeInTheDocument();
  expect(within(s2).getByText('Offers waiting for an answer')).toBeInTheDocument();
  expect(within(s2).getByText('Offers paused until 19:00')).toBeInTheDocument();
  expect(within(s2).getByText('Estimated from capacity')).toBeInTheDocument();
  expect(screen.getByRole('listitem', { name: 'Seelampur Site 1' })).not.toHaveClass('so-gap');
  expect(screen.getByText('Arjun · On a Job')).toBeInTheDocument();
  expect(screen.getByText('Volunteer · Available')).toBeInTheDocument();
  expect(screen.getByText('map of O1')).toBeInTheDocument();
  expect(screen.getByText(/Food was discarded/)).toBeInTheDocument();
  expect(api.overview).toHaveBeenCalledWith('O1');
});

it('links each Site to act on its behalf', async () => {
  renderPage(apiWith(overview()));
  const link = await screen.findByRole('link', { name: 'Open Shahdara Site 2' });
  expect(link).toHaveAttribute('href', '/site/S2');
});

it('shows the empty state', async () => {
  renderPage(apiWith(overview({ sites: [] })));
  expect(await screen.findByText('No Sites yet.')).toBeInTheDocument();
});

it('shows an error with retry', async () => {
  const api = { ...fakeSiteApi(), overview: vi.fn().mockRejectedValueOnce(new Error('x')).mockResolvedValue(overview()) };
  renderPage(api);
  (await screen.findByRole('button', { name: 'Try again' })).click();
  expect(await screen.findByText('Sites')).toBeInTheDocument();
});

it('asks other roles to switch', () => {
  renderPage(apiWith(overview()), { role: 'SITE_INCHARGE', scopeId: 'S1' });
  expect(screen.getByText(/Org Admin role/)).toBeInTheDocument();
});
