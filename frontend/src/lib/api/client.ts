import { NetworkError, ServerError, toApiError } from './errors';
import { type ActiveRole, formatActiveRole } from './roles';

type MaybePromise<T> = T | Promise<T>;

export interface ApiClientOptions {
  /** e.g. `https://<api-id>.execute-api.ap-south-1.amazonaws.com/v1` */
  baseUrl: string;
  /** Cognito ID token, or null when signed out. */
  getToken: () => MaybePromise<string | null>;
  getActiveRole: () => ActiveRole | null;
  fetch?: typeof fetch;
  newIdempotencyKey?: () => string;
}

export interface RequestOptions {
  query?: Record<string, string | number | boolean | undefined>;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  /**
   * POST only. Pass the same key when retrying the same action so the server returns the
   * first result instead of doing it twice. Defaults to a new UUID per call.
   */
  idempotencyKey?: string;
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

/** `/public/*` needs no sign-in (docs/api.md §1). */
const isPublic = (path: string) => path === '/public' || path.startsWith('/public/');

export function createApiClient(options: ApiClientOptions) {
  const baseUrl = options.baseUrl.replace(/\/+$/, '');
  const doFetch = options.fetch ?? ((...args: Parameters<typeof fetch>) => fetch(...args));
  const newKey = options.newIdempotencyKey ?? (() => crypto.randomUUID());

  async function request<T>(method: Method, path: string, body?: unknown, opts: RequestOptions = {}): Promise<T> {
    const url = new URL(baseUrl + (path.startsWith('/') ? path : `/${path}`), window.location.origin);
    for (const [k, v] of Object.entries(opts.query ?? {})) {
      if (v !== undefined) url.searchParams.set(k, String(v));
    }

    const headers = new Headers({ Accept: 'application/json', ...opts.headers });
    if (body !== undefined) headers.set('Content-Type', 'application/json');
    if (!isPublic(path)) {
      const token = await options.getToken();
      if (token) headers.set('Authorization', `Bearer ${token}`);
      const role = options.getActiveRole();
      if (role) headers.set('X-Active-Role', formatActiveRole(role));
    }
    if (method === 'POST') headers.set('Idempotency-Key', opts.idempotencyKey ?? newKey());

    let res: Response;
    try {
      res = await doFetch(url.toString(), {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: opts.signal,
      });
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') throw e;
      throw new NetworkError({ status: 0, code: 'NETWORK_ERROR', message: e instanceof Error ? e.message : 'Network error' });
    }

    const text = await res.text();
    let data: unknown = undefined;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        if (res.ok) {
          throw new ServerError({ status: res.status, code: 'INVALID_RESPONSE', message: 'Response was not JSON' });
        }
      }
    }

    if (!res.ok) throw toApiError(res.status, data, res.headers);
    return data as T;
  }

  return {
    request,
    get: <T>(path: string, opts?: RequestOptions) => request<T>('GET', path, undefined, opts),
    post: <T>(path: string, body?: unknown, opts?: RequestOptions) => request<T>('POST', path, body, opts),
    put: <T>(path: string, body?: unknown, opts?: RequestOptions) => request<T>('PUT', path, body, opts),
    patch: <T>(path: string, body?: unknown, opts?: RequestOptions) => request<T>('PATCH', path, body, opts),
    delete: <T>(path: string, opts?: RequestOptions) => request<T>('DELETE', path, undefined, opts),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
