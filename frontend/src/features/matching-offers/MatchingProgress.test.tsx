import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { MatchingProgress } from './MatchingProgress';
import { type ListingProgress, type ProgressApi, ProgressApiContext, type ShareProgress } from './progressApi';

const share = (over: Partial<ShareProgress> = {}): ShareProgress => ({
  shareId: 's1',
  siteArea: 'Shahdara',
  state: 'OFFERED',
  platesOffered: 200,
  platesAccepted: null,
  caution: false,
  isTopUp: false,
  replyBy: '2026-12-18T11:40:00Z',
  reason: null,
  ...over,
});

function fakeApi(listing: Partial<ListingProgress> = {}, shares: ShareProgress[] = [share()]): ProgressApi {
  return {
    get: vi.fn(async () => ({ listing: { listingId: 'L1', state: 'OPEN', plates: 300, ...listing }, shares })),
    remainder: vi.fn(async () => undefined),
    withdraw: vi.fn(async () => undefined),
    reduce: vi.fn(async () => undefined),
  };
}

function renderIt(api: ProgressApi) {
  return render(
    <ProgressApiContext.Provider value={api}>
      <MatchingProgress listingId="L1" />
    </ProgressApiContext.Provider>,
  );
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('shows each Share with Site area, Plates and state', async () => {
  renderIt(fakeApi({ state: 'PARTLY_MATCHED' }, [share(), share({ shareId: 's2', siteArea: 'Rohini', state: 'ACCEPTED', platesAccepted: 100, caution: true })]));
  expect(await screen.findByText('Shahdara · 200 Plates')).toBeInTheDocument();
  expect(screen.getByText('Rohini · 100 Plates')).toBeInTheDocument();
  expect(screen.getByText('100 of 300 Plates placed')).toBeInTheDocument();
  expect(screen.getByText('Caution: may arrive late')).toBeInTheDocument();
});

it('shows "finding another" while replanning', async () => {
  renderIt(fakeApi({}, [share({ state: 'REJECTED' }), share({ shareId: 's2', siteArea: 'Rohini' })]));
  expect(await screen.findByText('A Site said no: finding another…')).toBeInTheDocument();
});

it('asks the Donor when no Site is left', async () => {
  const api = fakeApi({ matching: { status: 'EXHAUSTED', unplacedPlates: 100, remainderAction: 'DONOR_DECIDES' } }, []);
  renderIt(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Keep trying' }));
  expect(api.remainder).toHaveBeenCalledWith('L1', 'KEEP_TRYING', undefined);
});

it('withdraws after confirming', async () => {
  const api = fakeApi();
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  renderIt(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Withdraw Listing' }));
  expect(api.withdraw).toHaveBeenCalledWith('L1');
});

it('lowers Plates only', async () => {
  const api = fakeApi();
  renderIt(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Lower Plates' }));
  const input = screen.getByLabelText('New number of Plates');
  await userEvent.clear(input);
  await userEvent.type(input, '300');
  expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
  await userEvent.clear(input);
  await userEvent.type(input, '250');
  await userEvent.click(screen.getByRole('button', { name: 'Save' }));
  expect(api.reduce).toHaveBeenCalledWith('L1', 250);
});

it('shows a withdrawn Listing', async () => {
  renderIt(fakeApi({ state: 'WITHDRAWN' }, []));
  expect(await screen.findByText(/Listing withdrawn/)).toBeInTheDocument();
});
