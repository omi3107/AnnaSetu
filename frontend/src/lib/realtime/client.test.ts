import { createRealtimeClient, type RealtimeOptions } from './client';
import { asWebSocket, FakeSocket } from '../../test/fakeSocket';

const URL_BASE = 'wss://ws.example.test/v1';

function setup(overrides: Partial<RealtimeOptions> = {}) {
  FakeSocket.reset();
  const client = createRealtimeClient({
    url: URL_BASE,
    getToken: async () => 'id-token',
    getActiveRole: () => ({ role: 'DONOR', scopeId: '01JD' }),
    WebSocketImpl: asWebSocket(FakeSocket),
    reconnectDelaysMs: [1_000, 5_000],
    pingIntervalMs: 60_000,
    ...overrides,
  });
  const statuses: string[] = [];
  client.onStatus((s) => statuses.push(s));
  return { client, statuses };
}

const flush = () => vi.advanceTimersByTimeAsync(0);

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe('realtime client', () => {
  it('connects with token and active role in the query string', async () => {
    const { client } = setup();
    client.subscribe({ listingId: 'L1' }, () => {});
    await flush();
    const url = new URL(FakeSocket.last.url);
    expect(url.origin + url.pathname).toBe(URL_BASE);
    expect(url.searchParams.get('token')).toBe('id-token');
    expect(url.searchParams.get('role')).toBe('DONOR:01JD');
  });

  it('subscribes on open and routes events by Listing/Job', async () => {
    const { client, statuses } = setup();
    const l1 = vi.fn();
    const j1 = vi.fn();
    client.subscribe({ listingId: 'L1' }, l1);
    client.subscribe({ jobId: 'J1' }, j1);
    await flush();
    FakeSocket.last.open();

    expect(statuses).toEqual(['connecting', 'open']);
    expect(FakeSocket.last.sent).toEqual([
      { action: 'subscribe', listingId: 'L1' },
      { action: 'subscribe', jobId: 'J1' },
    ]);
    FakeSocket.last.push({ type: 'listing.stateChanged', listingId: 'L1', data: { state: 'MATCHED' } });
    FakeSocket.last.push({ type: 'job.position', jobId: 'J1', data: {} });
    FakeSocket.last.push({ type: 'subscribed', data: { listingId: 'L1' } }); // no routing key
    FakeSocket.last.onmessage?.({ data: 'not json' });
    expect(l1).toHaveBeenCalledTimes(1);
    expect(l1.mock.calls[0]?.[0].data).toEqual({ state: 'MATCHED' });
    expect(j1).toHaveBeenCalledTimes(1);
  });

  it('routes notification pushes to the inbox without a server subscription', async () => {
    const { client } = setup();
    const inbox = vi.fn();
    const off = client.subscribe({ inbox: true }, inbox);
    await flush();
    FakeSocket.last.open();
    expect(FakeSocket.last.sent).toEqual([]);
    FakeSocket.last.push({ type: 'notification.new', data: { notificationId: 'N1' } });
    FakeSocket.last.push({ type: 'notification.closed', data: { notificationId: 'N1' } });
    expect(inbox).toHaveBeenCalledTimes(2);
    off();
    expect(FakeSocket.last.sent).toEqual([]);
  });

  it('shares one subscription per item and unsubscribes after the last listener', async () => {
    const { client } = setup();
    const offA = client.subscribe({ listingId: 'L1' }, () => {});
    const offB = client.subscribe({ listingId: 'L1' }, () => {});
    client.subscribe({ listingId: 'L2' }, () => {});
    await flush();
    const ws = FakeSocket.last;
    ws.open();
    expect(ws.sent.filter((m) => m.listingId === 'L1')).toHaveLength(1);
    offA();
    expect(ws.sent.some((m) => m.action === 'unsubscribe')).toBe(false);
    offB();
    expect(ws.sent.at(-1)).toEqual({ action: 'unsubscribe', listingId: 'L1' });
  });

  it('reconnects with backoff and resubscribes after a drop', async () => {
    const { client, statuses } = setup();
    client.subscribe({ listingId: 'L1' }, () => {});
    await flush();
    FakeSocket.last.open();
    FakeSocket.last.drop();
    expect(statuses.at(-1)).toBe('closed');

    await vi.advanceTimersByTimeAsync(999);
    expect(FakeSocket.instances).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1);
    expect(FakeSocket.instances).toHaveLength(2);

    FakeSocket.last.drop(); // failed again: next wait is 5 s
    await vi.advanceTimersByTimeAsync(4_999);
    expect(FakeSocket.instances).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(1);
    FakeSocket.last.open();
    expect(FakeSocket.last.sent).toEqual([{ action: 'subscribe', listingId: 'L1' }]);
    expect(statuses.at(-1)).toBe('open');
  });

  it('pings to keep the connection alive', async () => {
    const { client } = setup();
    client.subscribe({ listingId: 'L1' }, () => {});
    await flush();
    FakeSocket.last.open();
    await vi.advanceTimersByTimeAsync(60_000);
    expect(FakeSocket.last.sent.at(-1)).toEqual({ action: 'ping' });
  });

  it('closes the socket and stops reconnecting when nothing is watched', async () => {
    const { client, statuses } = setup();
    const off = client.subscribe({ listingId: 'L1' }, () => {});
    await flush();
    const ws = FakeSocket.last;
    ws.open();
    off();
    expect(ws.readyState).toBe(FakeSocket.CLOSED);
    expect(statuses.at(-1)).toBe('idle');
    await vi.advanceTimersByTimeAsync(60_000);
    expect(FakeSocket.instances).toHaveLength(1);
  });

  it('stays closed (polling) when no URL is configured', async () => {
    const { client } = setup({ url: undefined });
    client.subscribe({ listingId: 'L1' }, () => {});
    await flush();
    expect(client.getStatus()).toBe('closed');
    expect(FakeSocket.instances).toHaveLength(0);
  });

  it('waits for sign-in before connecting', async () => {
    let token: string | null = null;
    const { client } = setup({ getToken: async () => token });
    client.subscribe({ listingId: 'L1' }, () => {});
    await flush();
    expect(FakeSocket.instances).toHaveLength(0);
    token = 'later';
    await vi.advanceTimersByTimeAsync(1_000);
    expect(FakeSocket.instances).toHaveLength(1);
  });
});
