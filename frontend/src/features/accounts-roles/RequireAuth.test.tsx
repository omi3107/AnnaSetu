import { render, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { changeLanguage } from '../../i18n';
import { fakeAuth, makeMe } from '../../test/fakeAuth';
import { AuthContext, type AuthValue } from './AuthContext';
import { RequireAuth } from './RequireAuth';

beforeEach(async () => {
  await changeLanguage('en');
});

const me = makeMe({
  roles: [
    { role: 'DONOR', scopeId: 'd1', status: 'ACTIVE', onboardedAt: null },
    { role: 'SITE_INCHARGE', scopeId: 's1', status: 'ACTIVE', onboardedAt: null },
  ],
});

function open(path: string, auth: AuthValue) {
  const router = createMemoryRouter(
    [
      { path: '/sign-in', element: <p>Sign in</p> },
      { element: <RequireAuth />, children: [{ path: '/offers', element: <p>Offer inbox</p> }, { path: '/', element: <p>Home</p> }] },
    ],
    { initialEntries: [path] },
  );
  render(
    <AuthContext.Provider value={auth}>
      <RouterProvider router={router} />
    </AuthContext.Provider>,
  );
  return router;
}

it('switches to a held role and opens the screen (criterion 12)', async () => {
  const auth = fakeAuth({ me, activeRole: { role: 'DONOR', scopeId: 'd1' } });
  const router = open('/offers?role=SITE_INCHARGE:s1&tab=new', auth);
  await waitFor(() => expect(screen.getByText('Offer inbox')).toBeInTheDocument());
  expect(auth.switchRole).toHaveBeenCalledWith({ role: 'SITE_INCHARGE', scopeId: 's1' });
  expect(router.state.location.search).toBe('?tab=new');
});

it('does not switch when that role is already active', async () => {
  const auth = fakeAuth({ me, activeRole: { role: 'SITE_INCHARGE', scopeId: 's1' } });
  open('/offers?role=SITE_INCHARGE:s1', auth);
  await waitFor(() => expect(screen.getByText('Offer inbox')).toBeInTheDocument());
  expect(auth.switchRole).not.toHaveBeenCalled();
});

it.each(['SITE_INCHARGE:other', 'NOT_A_ROLE', 'VOLUNTEER:o1'])(
  'shows a safe message for a role not held (%s)',
  (role) => {
    const auth = fakeAuth({ me, activeRole: { role: 'DONOR', scopeId: 'd1' } });
    open(`/offers?role=${role}`, auth);
    expect(screen.getByRole('alert')).toHaveTextContent("role you don't have");
    expect(screen.queryByText('Offer inbox')).toBeNull();
    expect(screen.getByRole('link', { name: 'Go to home' })).toBeInTheDocument();
    expect(auth.switchRole).not.toHaveBeenCalled();
  },
);

it('ignores an invited role', () => {
  const invited = makeMe({ roles: [{ role: 'VOLUNTEER', scopeId: 'o1', status: 'INVITED', onboardedAt: null }] });
  open('/offers?role=VOLUNTEER:o1', fakeAuth({ me: invited }));
  expect(screen.getByRole('alert')).toBeInTheDocument();
});

it('keeps the deep link through sign-in (email and push links)', () => {
  const router = open('/offers?role=SITE_INCHARGE:s1', fakeAuth({ status: 'signedOut', me: null }));
  expect(router.state.location.pathname).toBe('/sign-in');
  expect(router.state.location.state).toEqual({ from: '/offers?role=SITE_INCHARGE:s1' });
});
