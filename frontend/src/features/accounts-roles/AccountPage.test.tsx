import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { changeLanguage } from '../../i18n';
import { ValidationError } from '../../lib/api';
import { fakeAuth, makeMe } from '../../test/fakeAuth';
import { renderRoute } from '../../test/renderRoute';

beforeEach(async () => {
  await changeLanguage('en');
});

it('edits name, phone and language', async () => {
  const user = userEvent.setup();
  const auth = fakeAuth();
  renderRoute('/account', auth);
  await user.clear(screen.getByLabelText('Name'));
  await user.type(screen.getByLabelText('Name'), 'Rajesh Kumar');
  await user.type(screen.getByLabelText('Phone'), '+919810000000');
  await user.selectOptions(screen.getByLabelText('App language'), 'hi');
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(auth.updateMe).toHaveBeenCalledWith({ name: 'Rajesh Kumar', phone: '+919810000000', preferredLanguage: 'hi' });
  expect(await screen.findByRole('status')).toHaveTextContent('Saved.');
});

it('shows field errors from the server', async () => {
  const user = userEvent.setup();
  const err = new ValidationError({
    status: 400,
    code: 'VALIDATION_FAILED',
    message: 'x',
    details: { fields: [{ field: 'phone', code: 'PHONE_INVALID' }] },
  });
  renderRoute('/account', fakeAuth({ updateMe: vi.fn(async () => Promise.reject(err)) }));
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByText('Enter a phone number with 10 to 15 digits.')).toBeInTheDocument();
});

it('lists roles and signs out', async () => {
  const user = userEvent.setup();
  const auth = fakeAuth();
  const { router } = renderRoute('/account', auth);
  expect(screen.getByText('Donor · active')).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Sign out' }));
  expect(auth.signOut).toHaveBeenCalled();
  expect(router.state.location.pathname).toBe('/sign-in');
});

it('welcome screen: tapping an invite opens that role\'s setup', async () => {
  const me = makeMe({ roles: [{ role: 'VOLUNTEER', scopeId: 'o1', status: 'INVITED', onboardedAt: null }] });
  const { router } = renderRoute('/welcome', fakeAuth({ me }));
  expect(screen.getByRole('heading', { name: 'Welcome! How will you use AnnaSetu?' })).toBeInTheDocument();
  await userEvent.click(screen.getByRole('link', { name: 'Volunteer · finish setup' }));
  expect(router.state.location.pathname).toBe('/roles/VOLUNTEER/o1/setup');
});

it('loading and error states while the account loads', async () => {
  const user = userEvent.setup();
  renderRoute('/jobs', fakeAuth({ status: 'loading' }));
  expect(screen.getByRole('status')).toHaveTextContent('Loading your account…');
  const auth = fakeAuth({ status: 'error' });
  renderRoute('/jobs', auth);
  await user.click(screen.getByRole('button', { name: 'Try again' }));
  expect(auth.reloadMe).toHaveBeenCalled();
});
