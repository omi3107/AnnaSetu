import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { changeLanguage } from '../../i18n';
import { fakeAuth, fakeCognito, makeMe } from '../../test/fakeAuth';
import { renderRoute } from '../../test/renderRoute';
import { CognitoError } from './cognito';

beforeEach(async () => {
  await changeLanguage('en');
});

/** The fake auth stays signed out, so RequireAuth bounces back; `from` keeps where sign-in sent us. */
function landedOn(router: { state: { location: { pathname: string; state: unknown } } }) {
  const { pathname, state } = router.state.location;
  return (state as { from?: string } | null)?.from ?? pathname;
}

function signedOut(cognito = fakeCognito(), me = makeMe()) {
  return fakeAuth({ status: 'signedOut', me: null, cognito, completeSignIn: vi.fn(async () => me) });
}

async function enterEmail(user: ReturnType<typeof userEvent.setup>, email = 'new@x.in') {
  await user.type(screen.getByLabelText('Email'), email);
  await user.click(screen.getByRole('button', { name: 'Send code' }));
}

it('signed-out users are sent to sign-in; the public dashboard stays open', () => {
  const { router } = renderRoute('/jobs', signedOut());
  expect(router.state.location.pathname).toBe('/sign-in');
  expect(screen.getByRole('link', { name: 'See the public impact dashboard' })).toBeInTheDocument();
  renderRoute('/impact', signedOut());
  expect(screen.getByRole('heading', { level: 1, name: "Food rescued for Delhi's shelters" })).toBeInTheDocument();
});

it('rejects a bad email without calling Cognito', async () => {
  const user = userEvent.setup();
  const auth = signedOut();
  renderRoute('/sign-in', auth);
  await enterEmail(user, 'nope');
  expect(screen.getByRole('alert')).toHaveTextContent('Enter a valid email address.');
  expect(auth.cognito.start).not.toHaveBeenCalled();
});

it('new email → code → "choose" screen with no roles (criterion 1)', async () => {
  const user = userEvent.setup();
  const auth = signedOut(fakeCognito(), makeMe({ roles: [] }));
  const { router } = renderRoute('/sign-in', auth);
  await enterEmail(user);
  expect(await screen.findByText('We sent your 8-digit code to new@x.in.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /Send a new code in 30 s/ })).toBeDisabled();
  await user.type(screen.getByLabelText('8-digit code'), '12345678');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
  expect(auth.completeSignIn).toHaveBeenCalled();
  await waitFor(() => expect(landedOn(router)).toBe('/welcome'));
});

it('a user with a role lands on home', async () => {
  const user = userEvent.setup();
  const { router } = renderRoute('/sign-in', signedOut());
  await enterEmail(user, 'rajesh@x.in');
  await user.type(await screen.findByLabelText('8-digit code'), '12345678');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
  await waitFor(() => expect(landedOn(router)).toBe('/'));
});

it('returns to a notification deep link after sign-in', async () => {
  const user = userEvent.setup();
  const { router } = renderRoute('/offers?role=DONOR:d1', signedOut());
  await enterEmail(user, 'rajesh@x.in');
  await user.type(await screen.findByLabelText('8-digit code'), '12345678');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
  await waitFor(() => expect(landedOn(router)).toBe('/offers?role=DONOR:d1'));
});

it('3 wrong codes → error and resend; no session (criterion 2)', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  const cognito = fakeCognito({
    verify: vi.fn(async () => Promise.reject(new CognitoError('CODE_WRONG', 'wrong'))),
  });
  const auth = signedOut(cognito);
  renderRoute('/sign-in', auth);
  await enterEmail(user, 'a@x.in');
  const box = await screen.findByLabelText('8-digit code');
  for (let i = 0; i < 3; i++) {
    await user.clear(box);
    await user.type(box, '00000000');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));
  }
  expect(screen.getByRole('alert')).toHaveTextContent('Too many wrong codes. Send a new code to try again.');
  expect(screen.getByLabelText('8-digit code')).toBeDisabled();
  expect(auth.completeSignIn).not.toHaveBeenCalled();
  await user.click(screen.getByRole('button', { name: 'Send a new code' }));
  expect(cognito.resend).toHaveBeenCalled();
  expect(screen.getByLabelText('8-digit code')).toBeEnabled();
  act(() => void vi.useRealTimers());
});

it.each([
  ['CODE_EXPIRED', 'That code has expired. Send a new code.'],
  ['TOO_MANY_TRIES', 'Too many tries. Wait a few minutes, then try again.'],
] as const)('%s shows its message', async (code, text) => {
  const user = userEvent.setup();
  const cognito = fakeCognito({ verify: vi.fn(async () => Promise.reject(new CognitoError(code, 'x'))) });
  renderRoute('/sign-in', signedOut(cognito));
  await enterEmail(user, 'a@x.in');
  await user.type(await screen.findByLabelText('8-digit code'), '11111111');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
  expect(screen.getByRole('alert')).toHaveTextContent(text);
});

it('change email goes back to the email step', async () => {
  const user = userEvent.setup();
  renderRoute('/sign-in', signedOut());
  await enterEmail(user, 'a@x.in');
  await user.click(await screen.findByRole('button', { name: 'Change email' }));
  expect(screen.getByLabelText('Email')).toBeInTheDocument();
});

it('a new email gets a 6-digit code box', async () => {
  const user = userEvent.setup();
  const cognito = fakeCognito({ start: vi.fn(async (email: string) => ({ email, kind: 'signUp' as const, session: 's1' })) });
  const auth = signedOut(cognito);
  renderRoute('/sign-in', auth);
  await enterEmail(user);
  await user.type(await screen.findByLabelText('6-digit code'), '123456');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
  expect(auth.completeSignIn).toHaveBeenCalled();
});
