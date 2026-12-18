import { act, renderHook } from '@testing-library/react';
import { createRealtimeClient } from './client';
import { asWebSocket, FakeSocket } from '../../test/fakeSocket';
import { POLL_INTERVAL_MS, useLiveResource } from './useLiveResource';

function makeClient(url: string | undefined = 'wss://ws.example.test/v1') {
  FakeSocket.reset();
  return createRealtimeClient({
    url,
    getToken: async () => 'tok',
    getActiveRole: () => ({ role: 'DONOR', scopeId: 'D1' }),
    WebSocketImpl: asWebSocket(FakeSocket),
    reconnectDelaysMs: [1_000],
    pingIntervalMs: 600_000,
  });
}

const tick = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe('useLiveResource', () => {
  it('loads once, then refetches on each pushed event while live', async () => {
    const client = makeClient();
    let n = 0;
    const load = vi.fn(async () => ++n);
    const { result } = renderHook(() => useLiveResource({ listingId: 'L1' }, load, { client }));
    await tick();
    act(() => FakeSocket.last.open());
    await tick();

    expect(result.current.isLive).toBe(true);
    const callsWhenLive = load.mock.calls.length;
    act(() => FakeSocket.last.push({ type: 'listing.stateChanged', listingId: 'L1', data: {} }));
    await tick();
    expect(load).toHaveBeenCalledTimes(callsWhenLive + 1);
    expect(result.current.data).toBe(n);

    await tick(POLL_INTERVAL_MS * 3);
    expect(load).toHaveBeenCalledTimes(callsWhenLive + 1); // no polling while live
  });

  it('polls every 5 s while the socket is down, and stops when it is back', async () => {
    const client = makeClient();
    const load = vi.fn(async () => 'x');
    const { result } = renderHook(() => useLiveResource({ jobId: 'J1' }, load, { client }));
    await tick();
    act(() => FakeSocket.last.open());
    await tick();
    act(() => FakeSocket.last.drop());
    await tick();
    expect(result.current.isLive).toBe(false);

    load.mockClear();
    await tick(POLL_INTERVAL_MS);
    expect(load).toHaveBeenCalledTimes(1);
    // The 1 s reconnect already created a new socket; bring it up.
    act(() => FakeSocket.last.open());
    await tick();
    expect(result.current.isLive).toBe(true);
    expect(FakeSocket.last.sent).toContainEqual({ action: 'subscribe', jobId: 'J1' });
    const afterBack = load.mock.calls.length; // includes one catch-up refetch
    expect(afterBack).toBe(2);
    await tick(POLL_INTERVAL_MS * 2);
    expect(load).toHaveBeenCalledTimes(afterBack);
  });

  it('polls when no WebSocket URL is configured', async () => {
    const client = makeClient(undefined);
    const load = vi.fn(async () => 1);
    const { result } = renderHook(() => useLiveResource({ listingId: 'L1' }, load, { client }));
    await tick();
    expect(result.current.isLive).toBe(false);
    await tick(POLL_INTERVAL_MS * 2);
    expect(load).toHaveBeenCalledTimes(3); // initial + 2 polls
  });

  it('keeps the last data and exposes the error when a load fails', async () => {
    const client = makeClient(undefined);
    const load = vi.fn<() => Promise<number>>().mockResolvedValueOnce(1).mockRejectedValueOnce(new Error('offline'));
    const { result } = renderHook(() => useLiveResource({ listingId: 'L1' }, load, { client }));
    await tick();
    expect(result.current.data).toBe(1);
    await tick(POLL_INTERVAL_MS);
    expect(result.current.data).toBe(1);
    expect(result.current.error).toBeInstanceOf(Error);
  });

  it('unsubscribes and stops polling on unmount', async () => {
    const client = makeClient();
    const load = vi.fn(async () => 1);
    const { unmount } = renderHook(() => useLiveResource({ listingId: 'L1' }, load, { client }));
    await tick();
    act(() => FakeSocket.last.open());
    await tick();
    unmount();
    expect(FakeSocket.last.sent.at(-1)).toEqual({ action: 'unsubscribe', listingId: 'L1' });
    load.mockClear();
    await tick(POLL_INTERVAL_MS * 3);
    expect(load).not.toHaveBeenCalled();
  });

  it('does not resubscribe when re-rendered with an equal subject', async () => {
    const client = makeClient();
    const load = vi.fn(async () => 1);
    const { rerender } = renderHook(({ id }) => useLiveResource({ listingId: id }, load, { client }), {
      initialProps: { id: 'L1' },
    });
    await tick();
    act(() => FakeSocket.last.open());
    rerender({ id: 'L1' });
    await tick();
    expect(FakeSocket.last.sent.filter((m) => m.action === 'subscribe')).toHaveLength(1);
  });

  it('passes events to onEvent', async () => {
    const client = makeClient();
    const onEvent = vi.fn();
    renderHook(() => useLiveResource({ listingId: 'L1' }, async () => 1, { client, onEvent }));
    await tick();
    act(() => FakeSocket.last.open());
    act(() => FakeSocket.last.push({ type: 'offer.new', listingId: 'L1', data: { plates: 50 } }));
    expect(onEvent).toHaveBeenCalledWith(expect.objectContaining({ type: 'offer.new' }));
  });
});
