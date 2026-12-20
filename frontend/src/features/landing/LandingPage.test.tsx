import { screen } from '@testing-library/react';
import { changeLanguage } from '../../i18n';
import { fakeAuth } from '../../test/fakeAuth';
import { renderRoute, setViewportDesktop } from '../../test/renderRoute';

beforeEach(async () => {
  await changeLanguage('en');
  setViewportDesktop(false);
});

it('signed-out visitors see the landing at /, with two doors', () => {
  const { router } = renderRoute('/', fakeAuth({ status: 'signedOut', me: null }));
  expect(router.state.location.pathname).toBe('/');
  expect(screen.getByRole('heading', { level: 1, name: /Warm food/ })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/sign-in');
  expect(screen.getByRole('link', { name: 'See impact' })).toHaveAttribute('href', '/impact');
  expect(screen.getByRole('button', { name: 'Snow effect' })).toHaveAttribute('aria-pressed');
});
