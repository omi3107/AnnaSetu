import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { ApiError } from '../../lib/api';
import { fakeAuth } from '../../test/fakeAuth';
import { AuthContext, DonorApiContext } from '../accounts-roles';
import { type SiteApi, SiteApiContext, type SiteView } from './siteApi';
import { SitePage, SiteSettingsPage } from './SitePage';

vi.mock('../accounts-roles/PinMap', () => ({ PinMap: () => <div data-testid="pin" /> }));

export function siteView(over: Partial<SiteView> = {}): SiteView {
  return {
    siteId: 'S1',
    orgId: 'O1',
    name: 'Seelampur Site 1',
    sensitive: false,
    capacity: 100,
    diets: ['VEG', 'NON_VEG'],
    canReheat: false,
    storagePlates: 0,
    mealServices: [{ mealServiceId: 'ms-dinner', name: 'Dinner', start: '19:00', end: '01:00' }],
    paused: false,
    offersPausedUntil: null,
    pauseReason: null,
    pendingOffers: 2,
    today: [
      {
        mealServiceId: 'ms-dinner',
        name: 'Dinner',
        start: '19:00',
        end: '01:00',
        date: '2026-12-18',
        headcount: 80,
        platesReceived: 30,
        need: 50,
        estimated: false,
        current: true,
        inProgress: false,
        yesterdayHeadcount: 75,
      },
    ],
    ...over,
  };
}

export function fakeSiteApi(view: SiteView = siteView()): SiteApi {
  return {
    get: vi.fn(async () => view),
    setHeadcount: vi.fn(async (_s, _d, _m, n) => siteView({ today: [{ ...view.today[0]!, headcount: n }] })),
    pause: vi.fn(async (_s, paused) =>
      siteView({ paused, offersPausedUntil: paused ? '2026-12-19T13:30:00Z' : null }),
    ),
    update: vi.fn(async (_s, settings) => siteView(settings as Partial<SiteView>)),
  };
}

function renderAt(api: SiteApi, path = '/site', role: { role: string; scopeId: string } = { role: 'SITE_INCHARGE', scopeId: 'S1' }) {
  return render(
    <AuthContext.Provider value={fakeAuth({ activeRole: role as never })}>
      <SiteApiContext.Provider value={api}>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/site" element={<SitePage />} />
            <Route path="/site/settings" element={<SiteSettingsPage />} />
            <Route path="/site/:siteId" element={<SitePage />} />
            <Route path="/site/:siteId/settings" element={<SiteSettingsPage />} />
          </Routes>
        </MemoryRouter>
      </SiteApiContext.Provider>
    </AuthContext.Provider>,
  );
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('shows Headcount, received and Need for the next Meal Service', async () => {
  renderAt(fakeSiteApi());
  const card = (await screen.findByRole('heading', { name: /Dinner/ })).closest('li')!;
  expect(within(card).getByText('Next')).toBeInTheDocument();
  expect(within(card).getByText('50')).toBeInTheDocument();
  expect(screen.getByText('2 pending Offers')).toBeInTheDocument();
});

it('prompts for a missing Headcount and copies yesterday in one tap', async () => {
  const view = siteView();
  view.today[0] = { ...view.today[0]!, headcount: null, need: 70, estimated: true };
  const api = fakeSiteApi(view);
  renderAt(api);
  expect(await screen.findByText('Enter Headcount for Dinner')).toBeInTheDocument();
  expect(screen.getByText('Estimated from capacity')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Same as yesterday (75)' }));
  expect(api.setHeadcount).toHaveBeenCalledWith('S1', '2026-12-18', 'ms-dinner', 75);
});

it('steps the Headcount and saves it', async () => {
  const api = fakeSiteApi();
  renderAt(api);
  await userEvent.click(await screen.findByRole('button', { name: 'More' }));
  await userEvent.click(screen.getByRole('button', { name: 'Save' }));
  expect(api.setHeadcount).toHaveBeenCalledWith('S1', '2026-12-18', 'ms-dinner', 85);
});

it('keeps the value and offers retry when saving fails', async () => {
  const api = fakeSiteApi();
  api.setHeadcount = vi.fn().mockRejectedValueOnce(new Error('net')).mockResolvedValue(siteView());
  renderAt(api);
  await userEvent.click(await screen.findByRole('button', { name: 'More' }));
  await userEvent.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByText(/Couldn't save/)).toBeInTheDocument();
  expect(screen.getByLabelText('Headcount for Dinner')).toHaveValue(85);
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(api.setHeadcount).toHaveBeenLastCalledWith('S1', '2026-12-18', 'ms-dinner', 85);
});

it('pauses Offers and shows the banner with Resume', async () => {
  const api = fakeSiteApi();
  renderAt(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Pause Offers' }));
  await userEvent.type(screen.getByLabelText('Reason (optional)'), 'Kitchen full');
  await userEvent.click(screen.getByRole('button', { name: 'Pause now' }));
  expect(api.pause).toHaveBeenCalledWith('S1', true, 'Kitchen full');
  expect(await screen.findByText('Offers paused until 19:00')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Resume Offers' }));
  expect(api.pause).toHaveBeenLastCalledWith('S1', false, undefined);
});

it('shows last known numbers offline and disables updates', async () => {
  const spy = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
  renderAt(fakeSiteApi());
  expect(await screen.findByText(/You're offline/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Pause Offers' })).toBeDisabled();
  expect(screen.getByLabelText('Headcount for Dinner')).toBeDisabled();
  spy.mockRestore();
});

it('labels Org Admin actions on behalf of the Site', async () => {
  renderAt(fakeSiteApi(), '/site/S1', { role: 'ORG_ADMIN', scopeId: 'O1' });
  expect(await screen.findByText('Acting on behalf of Seelampur Site 1')).toBeInTheDocument();
});

it('asks other roles to switch', () => {
  renderAt(fakeSiteApi(), '/site', { role: 'DONOR', scopeId: 'd1' });
  expect(screen.getByText(/Site In-charge role/)).toBeInTheDocument();
});

describe('Site settings', () => {
  it('Site In-charge edits storage only; other fields read-only', async () => {
    const api = fakeSiteApi();
    renderAt(api, '/site/settings');
    const storage = await screen.findByLabelText('Plates we can store');
    await userEvent.clear(storage);
    await userEvent.type(storage, '40');
    expect(screen.queryByLabelText(/Sensitive Site/)).not.toBeInTheDocument();
    expect(screen.getByText('Only your Org Admin can change these.')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(api.update).toHaveBeenCalledWith('S1', { storagePlates: 40 });
  });

  it('Org Admin sees an inline error for overlapping Meal Services', async () => {
    renderAt(fakeSiteApi(), '/site/S1/settings', { role: 'ORG_ADMIN', scopeId: 'O1' });
    await userEvent.click(await screen.findByRole('button', { name: 'Add Meal Service' }));
    const names = screen.getAllByLabelText('Meal name');
    await userEvent.type(names[1]!, 'Late dinner');
    const starts = screen.getAllByLabelText('Starts');
    await userEvent.clear(starts[1]!);
    await userEvent.type(starts[1]!, '20:00');
    expect(await screen.findByText("Meal Services can't overlap.")).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
  });

  it('Org Admin saves the Sensitive flag', async () => {
    const api = fakeSiteApi();
    renderAt(api, '/site/S1/settings', { role: 'ORG_ADMIN', scopeId: 'O1' });
    await userEvent.click(await screen.findByLabelText(/Sensitive Site/));
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(api.update).toHaveBeenCalledWith('S1', expect.objectContaining({ sensitive: true }));
    expect(await screen.findByText('Saved')).toBeInTheDocument();
  });

  it('shows a server validation error', async () => {
    const api = fakeSiteApi();
    api.update = vi.fn().mockRejectedValue(new ApiError({ status: 400, code: 'VALIDATION_FAILED', message: 'x' }));
    renderAt(api, '/site/S1/settings', { role: 'ORG_ADMIN', scopeId: 'O1' });
    await userEvent.click(await screen.findByRole('button', { name: 'Save' }));
    expect(await screen.findByText(/not valid/)).toBeInTheDocument();
  });
});

it('Org Admin picks a searched address and saves its pin', async () => {
  const api = fakeSiteApi();
  const places = { searchPlaces: vi.fn(async () => [{ text: 'Gali 4, Seelampur', lat: 28.67, lng: 77.27, area: 'Seelampur', city: 'delhi' }]) };
  render(
    <AuthContext.Provider value={fakeAuth({ activeRole: { role: 'ORG_ADMIN', scopeId: 'O1' } as never })}>
      <DonorApiContext.Provider value={places as never}>
        <SiteApiContext.Provider value={api}>
          <MemoryRouter initialEntries={['/site/S1/settings']}>
            <Routes>
              <Route path="/site/:siteId/settings" element={<SiteSettingsPage />} />
            </Routes>
          </MemoryRouter>
        </SiteApiContext.Provider>
      </DonorApiContext.Provider>
    </AuthContext.Provider>,
  );
  await userEvent.type(await screen.findByLabelText('Search address'), 'Seelampur');
  await userEvent.click(screen.getByRole('button', { name: 'Search' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Gali 4, Seelampur' }));
  expect(screen.getByTestId('pin')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Save' }));
  expect(api.update).toHaveBeenCalledWith(
    'S1',
    expect.objectContaining({ exactAddress: 'Gali 4, Seelampur', location: { lat: 28.67, lng: 77.27 } }),
  );
});
