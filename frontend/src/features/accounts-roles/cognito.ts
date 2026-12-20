/**
 * Email one-time code sign-in against Cognito (Essentials passwordless, D91).
 * Plain fetch to the Cognito JSON API: no SDK needed for these five calls.
 *
 * New email: SignUp (no password) → code by email → ConfirmSignUp → sign in with its session.
 * Known email: InitiateAuth USER_AUTH + EMAIL_OTP → code → RespondToAuthChallenge.
 * The user sees the same "enter the code" step either way.
 */

export interface Tokens {
  idToken: string;
  refreshToken: string;
  /** Epoch ms when the ID token expires. */
  expiresAt: number;
}

export interface PendingSignIn {
  email: string;
  kind: 'signUp' | 'signIn';
  session: string;
}

/** Cognito fixes these lengths: 6 for the sign-up confirmation, 8 for the sign-in email code. */
export const CODE_LENGTH = { signUp: 6, signIn: 8 } as const;

export type CognitoErrorCode =
  | 'CODE_WRONG'
  | 'CODE_EXPIRED'
  | 'TOO_MANY_TRIES'
  | 'SESSION_EXPIRED'
  | 'CONFIRMED_SIGN_IN_AGAIN'
  | 'NETWORK'
  | 'UNKNOWN';

export class CognitoError extends Error {
  constructor(
    readonly code: CognitoErrorCode,
    message: string,
  ) {
    super(message);
    this.name = 'CognitoError';
  }
}

const ERROR_MAP: Record<string, CognitoErrorCode> = {
  CodeMismatchException: 'CODE_WRONG',
  ExpiredCodeException: 'CODE_EXPIRED',
  LimitExceededException: 'TOO_MANY_TRIES',
  TooManyRequestsException: 'TOO_MANY_TRIES',
  TooManyFailedAttemptsException: 'TOO_MANY_TRIES',
  NotAuthorizedException: 'SESSION_EXPIRED',
};

export interface CognitoConfig {
  region: string;
  clientId: string;
  fetch?: typeof fetch;
  now?: () => number;
}

type Json = Record<string, unknown>;

export function createCognitoAuth(config: CognitoConfig) {
  const endpoint = `https://cognito-idp.${config.region}.amazonaws.com/`;
  const doFetch = config.fetch ?? ((...a: Parameters<typeof fetch>) => fetch(...a));
  const now = config.now ?? Date.now;
  const ClientId = config.clientId;

  async function call(target: string, body: Json): Promise<Json> {
    let res: Response;
    try {
      res = await doFetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-amz-json-1.1',
          'X-Amz-Target': `AWSCognitoIdentityProviderService.${target}`,
        },
        body: JSON.stringify(body),
      });
    } catch {
      throw new CognitoError('NETWORK', 'Network error');
    }
    const data = (await res.json().catch(() => ({}))) as Json;
    if (!res.ok) {
      const type = String(data.__type ?? '').split('#').pop() ?? '';
      throw Object.assign(new CognitoError(ERROR_MAP[type] ?? 'UNKNOWN', String(data.message ?? type)), {
        type,
      });
    }
    return data;
  }

  function tokens(result: Json, refreshToken?: string): Tokens {
    const r = result.AuthenticationResult as Json | undefined;
    if (!r?.IdToken) throw new CognitoError('UNKNOWN', 'No tokens returned');
    return {
      idToken: String(r.IdToken),
      refreshToken: String(r.RefreshToken ?? refreshToken ?? ''),
      expiresAt: now() + Number(r.ExpiresIn ?? 3600) * 1000,
    };
  }

  async function startEmailOtp(email: string, session?: string): Promise<Json> {
    return call('InitiateAuth', {
      ClientId,
      AuthFlow: 'USER_AUTH',
      AuthParameters: { USERNAME: email, PREFERRED_CHALLENGE: 'EMAIL_OTP' },
      ...(session ? { Session: session } : {}),
    });
  }

  return {
    /** Sends a code to the email; creates the account for a new email (D91). */
    async start(email: string): Promise<PendingSignIn> {
      try {
        const res = await call('SignUp', {
          ClientId,
          Username: email,
          UserAttributes: [{ Name: 'email', Value: email }],
        });
        return { email, kind: 'signUp', session: String(res.Session ?? '') };
      } catch (e) {
        if (!(e instanceof CognitoError) || (e as { type?: string }).type !== 'UsernameExistsException') throw e;
      }
      // An account that never confirmed its first code gets that code again.
      try {
        const res = await startEmailOtp(email);
        return { email, kind: 'signIn', session: String(res.Session ?? '') };
      } catch (e) {
        if ((e as { type?: string }).type !== 'UserNotConfirmedException') throw e;
        await call('ResendConfirmationCode', { ClientId, Username: email });
        return { email, kind: 'signUp', session: '' };
      }
    },

    /** Checks the code; returns tokens. Wrong code throws CODE_WRONG (the session stays usable). */
    async verify(pending: PendingSignIn, code: string): Promise<Tokens> {
      if (pending.kind === 'signUp') {
        const confirmed = await call('ConfirmSignUp', {
          ClientId,
          Username: pending.email,
          ConfirmationCode: code,
          ...(pending.session ? { Session: pending.session } : {}),
        });
        // Sign in right away with the session ConfirmSignUp returns (no second code).
        const session = String(confirmed.Session ?? '');
        if (!session) throw new CognitoError('CONFIRMED_SIGN_IN_AGAIN', 'Confirmed without a session');
        return tokens(await startEmailOtp(pending.email, session));
      }
      const res = await call('RespondToAuthChallenge', {
        ClientId,
        ChallengeName: 'EMAIL_OTP',
        Session: pending.session,
        ChallengeResponses: { USERNAME: pending.email, EMAIL_OTP_CODE: code },
      });
      return tokens(res);
    },

    /** New code. A known email gets a fresh sign-in session; a new one gets the sign-up code again. */
    async resend(pending: PendingSignIn): Promise<PendingSignIn> {
      if (pending.kind === 'signUp') {
        await call('ResendConfirmationCode', { ClientId, Username: pending.email });
        return pending;
      }
      const res = await startEmailOtp(pending.email);
      return { ...pending, session: String(res.Session ?? '') };
    },

    async refresh(refreshToken: string): Promise<Tokens> {
      const res = await call('InitiateAuth', {
        ClientId,
        AuthFlow: 'REFRESH_TOKEN_AUTH',
        AuthParameters: { REFRESH_TOKEN: refreshToken },
      });
      return tokens(res, refreshToken);
    },

    /** Revokes the refresh token so a copied one stops working. */
    async revoke(refreshToken: string): Promise<void> {
      await call('RevokeToken', { ClientId, Token: refreshToken });
    },
  };
}

export type CognitoAuth = ReturnType<typeof createCognitoAuth>;
