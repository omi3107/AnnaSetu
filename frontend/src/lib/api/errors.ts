/** Error codes from docs/api.md §1 "Errors", plus client-side ones. Unknown server codes pass through. */
export type ApiErrorCode =
  | 'VALIDATION_FAILED'
  | 'REASON_REQUIRED'
  | 'FSSAI_FORMAT_INVALID'
  | 'UNAUTHENTICATED'
  | 'ROLE_NOT_HELD'
  | 'NOT_YOURS'
  | 'ORG_NOT_VERIFIED'
  | 'SUSPENDED'
  | 'NOT_FOUND'
  | 'SHARE_NOT_OFFERED'
  | 'PLATES_ALREADY_CLAIMED'
  | 'INVALID_TRANSITION'
  | 'VERSION_CONFLICT'
  | 'ACCEPT_REQUIRED'
  | 'SPLIT_PROOF_REQUIRED'
  | 'RATE_LIMITED'
  | 'INTERNAL'
  // Client-side
  | 'NETWORK_ERROR'
  | 'INVALID_RESPONSE'
  | 'UNKNOWN'
  | (string & {});

export interface ApiErrorInit {
  status: number;
  code: ApiErrorCode;
  message: string;
  details?: Record<string, unknown>;
  requestId?: string;
}

/** Base class. `code` drives UI copy (render via i18n); `message` is the server's English fallback. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;
  readonly details: Record<string, unknown>;
  readonly requestId?: string;

  constructor(init: ApiErrorInit) {
    super(init.message);
    this.name = new.target.name;
    this.status = init.status;
    this.code = init.code;
    this.details = init.details ?? {};
    this.requestId = init.requestId;
  }
}

/** 400: bad input. */
export class ValidationError extends ApiError {}
/** 401: no or expired token: sign in again. */
export class UnauthenticatedError extends ApiError {}
/** 403: role not held, not yours, org not verified, suspended. */
export class ForbiddenError extends ApiError {}
/** 404: not found or not visible to the caller. */
export class NotFoundError extends ApiError {}
/** 409: state changed meanwhile: refresh and show the new state. */
export class ConflictError extends ApiError {}
/** 422: needs an explicit Decision (`ACCEPT_REQUIRED`) or a missing record step (`SPLIT_PROOF_REQUIRED`). */
export class ActionRequiredError extends ApiError {}
/** 429: throttled. `retryAfterSeconds` from the `Retry-After` header when sent. */
export class RateLimitedError extends ApiError {
  readonly retryAfterSeconds?: number;
  constructor(init: ApiErrorInit & { retryAfterSeconds?: number }) {
    super(init);
    this.retryAfterSeconds = init.retryAfterSeconds;
  }
}
/** 5xx. Show the request id so support can trace it. */
export class ServerError extends ApiError {}
/** Request never got a response (offline, DNS, CORS). Safe to retry with the same Idempotency-Key. */
export class NetworkError extends ApiError {}

const FALLBACK_CODE: Record<number, ApiErrorCode> = {
  400: 'VALIDATION_FAILED',
  401: 'UNAUTHENTICATED',
  404: 'NOT_FOUND',
  429: 'RATE_LIMITED',
};

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v);
}

/** Maps an HTTP error response (status + parsed body, if any) to a typed error. */
export function toApiError(status: number, body: unknown, headers?: Headers): ApiError {
  const err = isRecord(body) && isRecord(body.error) ? body.error : undefined;
  const details = err && isRecord(err.details) ? err.details : {};
  const code: ApiErrorCode =
    typeof err?.code === 'string' ? err.code : (FALLBACK_CODE[status] ?? (status >= 500 ? 'INTERNAL' : 'UNKNOWN'));
  const message = typeof err?.message === 'string' ? err.message : `Request failed with status ${status}`;
  const requestId =
    (typeof err?.requestId === 'string' ? err.requestId : undefined) ??
    (typeof details.requestId === 'string' ? details.requestId : undefined) ??
    headers?.get('x-amzn-requestid') ??
    headers?.get('x-request-id') ??
    undefined;
  const init: ApiErrorInit = { status, code, message, details, requestId };

  switch (status) {
    case 400:
      return new ValidationError(init);
    case 401:
      return new UnauthenticatedError(init);
    case 403:
      return new ForbiddenError(init);
    case 404:
      return new NotFoundError(init);
    case 409:
      return new ConflictError(init);
    case 422:
      return new ActionRequiredError(init);
    case 429: {
      const retryAfter = Number(headers?.get('retry-after'));
      return new RateLimitedError({ ...init, retryAfterSeconds: Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : undefined });
    }
    default:
      return status >= 500 ? new ServerError(init) : new ApiError(init);
  }
}
