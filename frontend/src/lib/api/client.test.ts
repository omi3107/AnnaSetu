import { createApiClient, type ApiClientOptions } from './client';
import {
  ActionRequiredError,
  ApiError,
  ConflictError,
  ForbiddenError,
  NetworkError,
  NotFoundError,
  RateLimitedError,
  ServerError,
  UnauthenticatedError,
  ValidationError,
} from './errors';

const BASE = 'https://api.example.test/v1';

function json(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

function setup(overrides: Partial<ApiClientOptions> = {}, response: () => Response = () => json(200, { ok: true })) {
  const fetchMock = vi.fn<typeof fetch>(async () => response());
  const client = createApiClient({
    baseUrl: `${BASE}/`,
    getToken: async () => 'id-token-123',
    getActiveRole: () => ({ role: 'SITE_INCHARGE', scopeId: '01JSITE' }),
    fetch: fetchMock,
    newIdempotencyKey: () => 'generated-key',
    ...overrides,
  });
  const lastCall = () => {
    const [url, init] = fetchMock.mock.calls.at(-1)!;
    return { url: String(url), init: init!, headers: new Headers(init!.headers) };
  };
  return { client, fetchMock, lastCall };
}

describe('api client requests', () => {
  it('adds the bearer token and active role header', async () => {
    const { client, lastCall } = setup();
    await expect(client.get('/me')).resolves.toEqual({ ok: true });
    const { url, init, headers } = lastCall();
    expect(url).toBe(`${BASE}/me`);
    expect(init.method).toBe('GET');
    expect(headers.get('Authorization')).toBe('Bearer id-token-123');
    expect(headers.get('X-Active-Role')).toBe('SITE_INCHARGE:01JSITE');
    expect(headers.get('Idempotency-Key')).toBeNull();
  });

  it('sends a role without scope for Platform Admin', async () => {
    const { client, lastCall } = setup({ getActiveRole: () => ({ role: 'PLATFORM_ADMIN' }) });
    await client.get('/me');
    expect(lastCall().headers.get('X-Active-Role')).toBe('PLATFORM_ADMIN');
  });

  it('omits auth headers when signed out or no role is active', async () => {
    const { client, lastCall } = setup({ getToken: () => null, getActiveRole: () => null });
    await client.get('/me');
    expect(lastCall().headers.has('Authorization')).toBe(false);
    expect(lastCall().headers.has('X-Active-Role')).toBe(false);
  });

  it('never sends the token to /public/*', async () => {
    const getToken = vi.fn(async () => 'id-token-123');
    const { client, lastCall } = setup({ getToken });
    await client.get('/public/stats');
    expect(getToken).not.toHaveBeenCalled();
    expect(lastCall().headers.has('Authorization')).toBe(false);
    expect(lastCall().headers.has('X-Active-Role')).toBe(false);
  });

  it('adds a new idempotency key to every POST and JSON-encodes the body', async () => {
    const { client, lastCall } = setup();
    await client.post('/shares/s1/accept', { decision: 'ACCEPT', reason: 'ok' });
    const { init, headers } = lastCall();
    expect(init.method).toBe('POST');
    expect(headers.get('Idempotency-Key')).toBe('generated-key');
    expect(headers.get('Content-Type')).toBe('application/json');
    expect(init.body).toBe('{"decision":"ACCEPT","reason":"ok"}');
  });

  it('reuses a caller-supplied idempotency key for retries', async () => {
    const { client, lastCall } = setup();
    await client.post('/listings/l1/confirm', { decision: 'ACCEPT' }, { idempotencyKey: 'retry-key' });
    expect(lastCall().headers.get('Idempotency-Key')).toBe('retry-key');
  });

  it('uses a UUID by default', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => json(200, {}));
    const client = createApiClient({ baseUrl: BASE, getToken: () => null, getActiveRole: () => null, fetch: fetchMock });
    await client.post('/listings');
    const key = new Headers(fetchMock.mock.calls[0]![1]!.headers).get('Idempotency-Key');
    expect(key).toMatch(/^[0-9a-f-]{36}$/);
  });

  it('builds query strings and skips undefined values', async () => {
    const { client, lastCall } = setup();
    await client.get('/listings', { query: { state: 'OPEN', limit: 20, cursor: undefined } });
    expect(lastCall().url).toBe(`${BASE}/listings?state=OPEN&limit=20`);
  });

  it('returns undefined for empty responses', async () => {
    const { client } = setup({}, () => new Response(null, { status: 204 }));
    await expect(client.post('/me/terms', { version: 'v1' })).resolves.toBeUndefined();
  });
});

describe('api client errors', () => {
  const body = (code: string, details = {}) => ({ error: { code, message: `msg ${code}`, details } });

  it.each([
    [400, 'REASON_REQUIRED', ValidationError],
    [401, 'UNAUTHENTICATED', UnauthenticatedError],
    [403, 'ROLE_NOT_HELD', ForbiddenError],
    [404, 'NOT_FOUND', NotFoundError],
    [409, 'SHARE_NOT_OFFERED', ConflictError],
    [422, 'ACCEPT_REQUIRED', ActionRequiredError],
    [429, 'RATE_LIMITED', RateLimitedError],
    [500, 'INTERNAL', ServerError],
    [503, 'INTERNAL', ServerError],
  ] as const)('maps %i %s to %o', async (status, code, ErrorClass) => {
    const { client } = setup({}, () => json(status, body(code, { field: 'reason' })));
    const err = await client.post('/x').catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ErrorClass);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status, code, message: `msg ${code}`, details: { field: 'reason' } });
  });

  it('reads the request id and Retry-After', async () => {
    const { client } = setup({}, () =>
      json(429, body('RATE_LIMITED'), { 'x-amzn-RequestId': 'req-1', 'Retry-After': '30' }),
    );
    const err = (await client.get('/x').catch((e: unknown) => e)) as RateLimitedError;
    expect(err.requestId).toBe('req-1');
    expect(err.retryAfterSeconds).toBe(30);
  });

  it('falls back to a code by status when the body is not the error format', async () => {
    const { client } = setup({}, () => new Response('<html>Bad Gateway</html>', { status: 502 }));
    const err = await client.get('/x').catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ServerError);
    expect(err).toMatchObject({ status: 502, code: 'INTERNAL', details: {} });
  });

  it('keeps unknown server codes', async () => {
    const { client } = setup({}, () => json(409, body('SOMETHING_NEW')));
    await expect(client.get('/x')).rejects.toMatchObject({ code: 'SOMETHING_NEW' });
  });

  it('throws NetworkError when the request never gets a response', async () => {
    const { client } = setup({}, () => {
      throw new TypeError('Failed to fetch');
    });
    await expect(client.get('/x')).rejects.toBeInstanceOf(NetworkError);
    await expect(client.get('/x')).rejects.toMatchObject({ status: 0, code: 'NETWORK_ERROR' });
  });

  it('rethrows aborts untouched', async () => {
    const { client } = setup({}, () => {
      throw new DOMException('aborted', 'AbortError');
    });
    await expect(client.get('/x')).rejects.toMatchObject({ name: 'AbortError' });
  });

  it('rejects a 2xx response that is not JSON', async () => {
    const { client } = setup({}, () => new Response('oops', { status: 200 }));
    await expect(client.get('/x')).rejects.toMatchObject({ code: 'INVALID_RESPONSE' });
  });
});
