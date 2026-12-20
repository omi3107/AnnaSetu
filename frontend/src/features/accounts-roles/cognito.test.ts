import { CognitoError, createCognitoAuth } from './cognito';

type Call = { target: string; body: Record<string, unknown> };

function fakeFetch(replies: Record<string, (body: Record<string, unknown>) => [number, unknown]>) {
  const calls: Call[] = [];
  const fetch = vi.fn(async (_url: string, init: RequestInit) => {
    const target = String((init.headers as Record<string, string>)['X-Amz-Target']).split('.').pop()!;
    const body = JSON.parse(String(init.body));
    calls.push({ target, body });
    const [status, data] = replies[target]!(body);
    return new Response(JSON.stringify(data), { status });
  });
  return { fetch: fetch as unknown as typeof globalThis.fetch, calls };
}

const tokens = { AuthenticationResult: { IdToken: 'id', RefreshToken: 'r', ExpiresIn: 3600 } };
const exists = [400, { __type: 'UsernameExistsException', message: 'exists' }] as [number, unknown];

it('new email: sign up, confirm the code, sign in with the session (no second code)', async () => {
  const { fetch, calls } = fakeFetch({
    SignUp: () => [200, { Session: 'su' }],
    ConfirmSignUp: () => [200, { Session: 'cs' }],
    InitiateAuth: () => [200, tokens],
  });
  const auth = createCognitoAuth({ region: 'ap-south-1', clientId: 'c', fetch, now: () => 0 });
  const pending = await auth.start('new@x.in');
  expect(pending).toEqual({ email: 'new@x.in', kind: 'signUp', session: 'su' });
  expect(await auth.verify(pending, '123456')).toEqual({ idToken: 'id', refreshToken: 'r', expiresAt: 3_600_000 });
  expect(calls.map((c) => c.target)).toEqual(['SignUp', 'ConfirmSignUp', 'InitiateAuth']);
  expect(calls[0]!.body).not.toHaveProperty('Password');
  expect(calls[2]!.body).toMatchObject({ AuthFlow: 'USER_AUTH', Session: 'cs' });
});

it('known email: email code challenge', async () => {
  const { fetch, calls } = fakeFetch({
    SignUp: () => exists,
    InitiateAuth: () => [200, { ChallengeName: 'EMAIL_OTP', Session: 'ia' }],
    RespondToAuthChallenge: () => [200, tokens],
  });
  const auth = createCognitoAuth({ region: 'ap-south-1', clientId: 'c', fetch });
  const pending = await auth.start('a@x.in');
  expect(pending.kind).toBe('signIn');
  await auth.verify(pending, '123456');
  expect(calls[1]!.body).toMatchObject({
    AuthFlow: 'USER_AUTH',
    AuthParameters: { USERNAME: 'a@x.in', PREFERRED_CHALLENGE: 'EMAIL_OTP' },
  });
  expect(calls[2]!.body).toMatchObject({
    ChallengeName: 'EMAIL_OTP',
    Session: 'ia',
    ChallengeResponses: { USERNAME: 'a@x.in', EMAIL_OTP_CODE: '123456' },
  });
});

it.each([
  ['CodeMismatchException', 'CODE_WRONG'],
  ['ExpiredCodeException', 'CODE_EXPIRED'],
  ['LimitExceededException', 'TOO_MANY_TRIES'],
  ['NotAuthorizedException', 'SESSION_EXPIRED'],
])('maps %s to %s', async (type, code) => {
  const { fetch } = fakeFetch({ RespondToAuthChallenge: () => [400, { __type: type, message: 'x' }] });
  const auth = createCognitoAuth({ region: 'ap-south-1', clientId: 'c', fetch });
  const err = await auth.verify({ email: 'a@x.in', kind: 'signIn', session: 's' }, '000000').catch((e) => e);
  expect(err).toBeInstanceOf(CognitoError);
  expect(err.code).toBe(code);
});

it('refresh keeps the refresh token; revoke sends it', async () => {
  const { fetch, calls } = fakeFetch({
    InitiateAuth: () => [200, { AuthenticationResult: { IdToken: 'id2', ExpiresIn: 3600 } }],
    RevokeToken: () => [200, {}],
  });
  const auth = createCognitoAuth({ region: 'ap-south-1', clientId: 'c', fetch, now: () => 0 });
  expect((await auth.refresh('r1')).refreshToken).toBe('r1');
  await auth.revoke('r1');
  expect(calls[1]).toEqual({ target: 'RevokeToken', body: { ClientId: 'c', Token: 'r1' } });
});

it('never-confirmed email: sends the sign-up code again', async () => {
  const { fetch, calls } = fakeFetch({
    SignUp: () => exists,
    InitiateAuth: () => [400, { __type: 'UserNotConfirmedException', message: 'x' }],
    ResendConfirmationCode: () => [200, {}],
    ConfirmSignUp: () => [200, {}],
  });
  const auth = createCognitoAuth({ region: 'ap-south-1', clientId: 'c', fetch });
  const pending = await auth.start('a@x.in');
  expect(pending.kind).toBe('signUp');
  await expect(auth.verify(pending, '123456')).rejects.toMatchObject({ code: 'CONFIRMED_SIGN_IN_AGAIN' });
  expect(calls.map((c) => c.target)).toEqual(['SignUp', 'InitiateAuth', 'ResendConfirmationCode', 'ConfirmSignUp']);
});
