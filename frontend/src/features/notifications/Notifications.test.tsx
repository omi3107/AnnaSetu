import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import type { RealtimeClient, ServerEvent } from '../../lib/realtime';
import { fakeAuth } from '../../test/fakeAuth';
import { AuthContext } from '../accounts-roles';
import { InboxProvider } from './InboxContext';
import { NotificationBell } from './NotificationBell';
import { NotificationsPage } from './NotificationsPage';
import { NotificationToast } from './NotificationToast';
import { type AppNotification, type Inbox, type NotificationsApi, NotificationsApiContext } from './notificationsApi';

const SI = { role: 'SITE_INCHARGE' as const, scopeId: 'S1' };

function note(over: Partial<AppNotification> = {}): AppNotification {
  return {
    notificationId: 'N1',
    type: 'OFFER_NEW',
    at: '2026-12-19T12:00:00Z',
    role: 'SITE_INCHARGE',
    scopeId: 'S1',
    params: { plates: 40 },
    actionNeeded: true,
    deepLink: '/offers?role=SITE_INCHARGE:S1',
    ...over,
  };
}

function fakeRealtime(status: 'open' | 'closed' = 'closed') {
  const listeners = new Set<(e: ServerEvent) => void>();
  const client = {
    subscribe: (_s: unknown, l: (e: ServerEvent) => void) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    onStatus: () => () => {},
    getStatus: () => status,
  } as unknown as RealtimeClient;
  return { client, emit: (e: ServerEvent) => act(() => listeners.forEach((l) => l(e))) };
}

function fakeApi(inbox: Inbox | (() => Promise<Inbox>)): NotificationsApi {
  return {
    inbox: vi.fn(typeof inbox === 'function' ? inbox : async () => inbox),
    markRead: vi.fn(async () => {}),
    readAll: vi.fn(async () => {}),
  };
}

function renderInbox(api: NotificationsApi, rt = fakeRealtime()) {
  const router = createMemoryRouter(
    [
      {
        path: '*',
        element: (
          <>
            <NotificationBell />
            <NotificationsPage />
            <NotificationToast />
          </>
        ),
      },
    ],
    { initialEntries: ['/notifications'] },
  );
  render(
    <AuthContext.Provider value={fakeAuth({ activeRole: SI })}>
      <NotificationsApiContext.Provider value={api}>
        <InboxProvider client={rt.client}>
          <RouterProvider router={router} />
        </InboxProvider>
      </NotificationsApiContext.Provider>
    </AuthContext.Provider>,
  );
  return { router, rt };
}

beforeEach(async () => {
  await changeLanguage('en');
  localStorage.clear();
});

it('shows the empty state', async () => {
  renderInbox(fakeApi({ items: [], unread: 0 }));
  expect(await screen.findByText('No notifications')).toBeInTheDocument();
});

it('lists Needs action first, greys closed alerts with who acted, and badges unread', async () => {
  const items = [
    note({ notificationId: 'N2', type: 'SHARE_REJECTED', actionNeeded: false, at: '2026-12-19T12:05:00Z' }),
    note({ notificationId: 'N1' }),
    note({
      notificationId: 'N3',
      type: 'OFFER_REMINDER',
      closedAt: '2026-12-19T12:06:00Z',
      closedByRole: 'SITE_INCHARGE:S1',
      readAt: '2026-12-19T12:06:00Z',
    }),
  ];
  renderInbox(fakeApi({ items, unread: 2 }));
  const needs = await screen.findByRole('region', { name: 'Needs action' });
  expect(needs).toHaveTextContent('New Offer: 40 Plates. Reply soon.');
  const rest = screen.getByRole('region', { name: 'Everything else' });
  expect(rest).toHaveTextContent('A Site rejected the Offer.');
  expect(rest).toHaveTextContent('Done by Site In-charge');
  expect(screen.getByRole('link', { name: 'Alerts, 2 unread' })).toHaveTextContent('2');
});

it('opens the deep link and marks the notification read on tap', async () => {
  const api = fakeApi({ items: [note()], unread: 1 });
  const { router } = renderInbox(api);
  fireEvent.click(await screen.findByText('New Offer: 40 Plates. Reply soon.'));
  expect(api.markRead).toHaveBeenCalledWith('N1');
  expect(router.state.location.pathname).toBe('/offers');
  expect(router.state.location.search).toBe('?role=SITE_INCHARGE:S1');
});

it('marks all read', async () => {
  const api = fakeApi({ items: [note()], unread: 1 });
  renderInbox(api);
  fireEvent.click(await screen.findByRole('button', { name: 'Mark all read' }));
  await waitFor(() => expect(api.readAll).toHaveBeenCalled());
});

it('shows an error with retry', async () => {
  const api = fakeApi(async () => {
    throw new Error('down');
  });
  renderInbox(api);
  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));
  await waitFor(() => expect(api.inbox).toHaveBeenCalledTimes(2));
});

it('shows the cached list with last updated time when offline', async () => {
  localStorage.setItem(
    'annasetu.inbox.SITE_INCHARGE:S1',
    JSON.stringify({ inbox: { items: [note()], unread: 1 }, savedAt: '2026-12-19T12:00:00Z' }),
  );
  renderInbox(
    fakeApi(async () => {
      throw new Error('offline');
    }),
  );
  expect(await screen.findByRole('status')).toHaveTextContent(/Offline\. Last updated/);
  expect(screen.getByText('New Offer: 40 Plates. Reply soon.')).toBeInTheDocument();
});

it('polls within 5 s while the socket is down (criterion 14)', async () => {
  vi.useFakeTimers();
  try {
    const api = fakeApi({ items: [], unread: 0 });
    renderInbox(api, fakeRealtime('closed'));
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(api.inbox).toHaveBeenCalledTimes(1);
    await act(() => vi.advanceTimersByTimeAsync(5_000));
    expect(api.inbox).toHaveBeenCalledTimes(2);
  } finally {
    vi.useRealTimers();
  }
});

it('shows a live action-needed banner with vibration, and ignores other roles', async () => {
  const vibrate = vi.fn();
  Object.defineProperty(navigator, 'vibrate', { value: vibrate, configurable: true });
  const rt = fakeRealtime('open');
  const api = fakeApi({ items: [], unread: 0 });
  renderInbox(api, rt);
  await screen.findByText('No notifications');
  rt.emit({ type: 'notification.new', data: { ...note(), role: 'VOLUNTEER', scopeId: 'O1' } });
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  rt.emit({ type: 'notification.new', data: { ...note() } });
  expect(screen.getByRole('alert')).toHaveTextContent('New Offer: 40 Plates. Reply soon.');
  expect(vibrate).toHaveBeenCalled();
  await waitFor(() => expect(api.inbox).toHaveBeenCalledTimes(3)); // refetch per push
  fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }));
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('renders Hindi text', async () => {
  await changeLanguage('hi');
  renderInbox(fakeApi({ items: [note()], unread: 1 }));
  expect(await screen.findByText('नया ऑफ़र: 40 प्लेट। जल्दी जवाब दें।')).toBeInTheDocument();
});
