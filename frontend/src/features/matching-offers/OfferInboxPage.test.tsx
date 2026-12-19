import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { ConflictError } from '../../lib/api';
import type { RealtimeClient, ServerEvent } from '../../lib/realtime';
import { fakeAuth } from '../../test/fakeAuth';
import { AuthContext } from '../accounts-roles';
import { OfferInboxPage } from './OfferInboxPage';
import { type Offer, type OffersApi, OffersApiContext } from './offersApi';

const NOW = Date.parse('2026-12-18T11:31:00Z');

function offer(over: Partial<Offer> = {}): Offer {
  return {
    shareId: 's1',
    listingId: 'L1',
    siteId: 'S1',
    state: 'OFFERED',
    platesOffered: 150,
    platesAccepted: null,
    dishes: [
      { dishId: 'dal', name: 'Dal', diet: 'VEG', ratio: 0.5, indivisible: false },
      { dishId: 'kheer', name: 'Kheer', diet: 'VEG', ratio: 0.75, indivisible: true },
    ],
    verdict: 'SAFE',
    reasons: [],
    safeUntil: '2026-12-18T16:30:00Z',
    expired: false,
    pickupArea: 'Connaught Place',
    expectedArrival: '2026-12-18T12:05:00Z',
    matchReason: { distanceKm: 3.2, travelMin: 20, need: 80, marginMin: 125 },
    reasonCodes: ['MATCH_REASON'],
    caution: false,
    isTopUp: false,
    offeredAt: '2026-12-18T11:30:00Z',
    replyBy: '2026-12-18T11:40:00Z',
    ...over,
  };
}

function fakeApi(items: Offer[] = [offer()]): OffersApi {
  return {
    list: vi.fn(async () => items),
    accept: vi.fn(async () => undefined),
    reject: vi.fn(async () => undefined),
  };
}

function renderPage(api: OffersApi, role = { role: 'SITE_INCHARGE' as const, scopeId: 'S1' }) {
  return render(
    <AuthContext.Provider value={fakeAuth({ activeRole: role })}>
      <OffersApiContext.Provider value={api}>
        <OfferInboxPage />
      </OffersApiContext.Provider>
    </AuthContext.Provider>,
  );
}

beforeEach(async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true, now: NOW });
  await changeLanguage('en');
});
afterEach(() => vi.useRealTimers());

it('shows the empty state', async () => {
  renderPage(fakeApi([]));
  expect(await screen.findByText('No Offers now.')).toBeInTheDocument();
});

it('asks for the Site In-charge role', () => {
  renderPage(fakeApi(), { role: 'DONOR' as never, scopeId: 'd1' });
  expect(screen.getByText(/Site In-charge role/)).toBeInTheDocument();
});

it('shows an error with retry', async () => {
  const api = fakeApi();
  api.list = vi.fn().mockRejectedValueOnce(new Error('x')).mockResolvedValue([]);
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('No Offers now.')).toBeInTheDocument();
});

it('lists an Offer with Plates, Dishes, Verdict and Reply Window', async () => {
  renderPage(fakeApi());
  const card = (await screen.findByText('150 Plates')).closest('article')!;
  expect(within(card).getByText('Dal, Kheer')).toBeInTheDocument();
  expect(within(card).getByText('Safe')).toBeInTheDocument();
  expect(within(card).getByText('Reply within 9:00')).toBeInTheDocument();
});

it('highlights the Offer after half the Reply Window (reminder)', async () => {
  vi.setSystemTime(Date.parse('2026-12-18T11:36:00Z'));
  renderPage(fakeApi());
  expect(await screen.findByText('Reply soon: 4:00 left')).toHaveClass('mo-reply--reminder');
});

it('detail shows Match Reason, estimated Need and Caution, never the address', async () => {
  renderPage(fakeApi([offer({ caution: true, reasonCodes: ['MATCH_REASON', 'NEED_ESTIMATED', 'CAUTION_LATE_FOR_SERVING'] })]));
  await userEvent.click(await screen.findByRole('button', { name: 'View Offer' }));
  expect(screen.getByText('3.2 km away · 80 waiting · 2 h to spare')).toBeInTheDocument();
  expect(screen.getByText(/Need was estimated/)).toBeInTheDocument();
  expect(screen.getByRole('note')).toHaveTextContent('may arrive late');
  expect(screen.getByText('Pickup from Connaught Place')).toBeInTheDocument();
  expect(screen.getByText(/Kheer · 75% · shared dish/)).toBeInTheDocument();
});

it('accepts fewer Plates than offered', async () => {
  const api = fakeApi();
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'View Offer' }));
  const input = screen.getByLabelText('Plates you will take');
  await userEvent.clear(input);
  await userEvent.type(input, '100');
  await userEvent.click(screen.getByRole('button', { name: 'I accept' }));
  expect(api.accept).toHaveBeenCalledWith('s1', { decision: 'ACCEPT', plates: 100 });
  expect(await screen.findByText('Accepted 100 Plates. Finding a Volunteer…')).toBeInTheDocument();
});

it('blocks Plates above the offer', async () => {
  renderPage(fakeApi());
  await userEvent.click(await screen.findByRole('button', { name: 'View Offer' }));
  const input = screen.getByLabelText('Plates you will take');
  await userEvent.clear(input);
  await userEvent.type(input, '151');
  expect(screen.getByRole('alert')).toHaveTextContent('Choose 1 to 150 Plates.');
  expect(screen.queryByRole('button', { name: 'I accept' })).not.toBeInTheDocument();
});

it('a late accept shows "someone already acted"', async () => {
  const api = fakeApi();
  api.accept = vi.fn().mockRejectedValue(new ConflictError({ status: 409, code: 'SHARE_NOT_OFFERED', message: 'x' }));
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'View Offer' }));
  await userEvent.click(screen.getByRole('button', { name: 'I accept' }));
  expect(await screen.findByRole('alert')).toBeInTheDocument();
});

it('an Offer that disappears while open shows it is no longer open', async () => {
  const api = fakeApi();
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'View Offer' }));
  api.list = vi.fn(async () => []);
  await act(async () => {
    vi.advanceTimersByTime(5_000);
  });
  expect(await screen.findByText(/no longer open/)).toBeInTheDocument();
});

it('rejects with a Reason and the food moves on', async () => {
  const api = fakeApi();
  renderPage(api);
  await userEvent.click(await screen.findByRole('button', { name: 'View Offer' }));
  await userEvent.click(screen.getByRole('button', { name: 'I reject' }));
  await userEvent.click(screen.getByRole('radio', { name: 'Too little time left' }));
  await userEvent.click(screen.getByRole('button', { name: 'Reject with this Reason' }));
  expect(api.reject).toHaveBeenCalledWith('s1', 'TOO_LITTLE_TIME');
  expect(await screen.findByText('Rejected. The food goes to another Site.')).toBeInTheDocument();
});

it('refetches when a notification is pushed, without polling while live', async () => {
  const listeners = new Set<(e: ServerEvent) => void>();
  const client = {
    subscribe: (_s: unknown, l: (e: ServerEvent) => void) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    onStatus: () => () => {},
    getStatus: () => 'open',
  } as unknown as RealtimeClient;
  const api = fakeApi([]);
  render(
    <AuthContext.Provider value={fakeAuth({ activeRole: { role: 'SITE_INCHARGE', scopeId: 'S1' } })}>
      <OffersApiContext.Provider value={api}>
        <OfferInboxPage client={client} />
      </OffersApiContext.Provider>
    </AuthContext.Provider>,
  );
  await screen.findByText(/no offers/i);
  await act(async () => vi.advanceTimersByTime(15_000));
  expect(api.list).toHaveBeenCalledTimes(1);
  vi.mocked(api.list).mockResolvedValue([offer()]);
  await act(async () => listeners.forEach((l) => l({ type: 'notification.new', at: '', data: {} } as ServerEvent)));
  expect(await screen.findByText(/150/)).toBeInTheDocument();
  expect(api.list).toHaveBeenCalledTimes(2);
});
