import { render } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { AuthContext, type AuthValue } from '../features/accounts-roles';
import '../i18n';
import { routes } from '../app/routes';
import { fakeAuth } from './fakeAuth';

export function setViewportDesktop(isDesktop: boolean): void {
  window.matchMedia = ((query: string) => ({
    matches: isDesktop,
    media: query,
    onchange: null,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
  })) as typeof window.matchMedia;
}

/** Renders the app at `path`, signed in as a Donor unless `auth` says otherwise. */
export function renderRoute(path: string, auth: AuthValue = fakeAuth()) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  return {
    router,
    auth,
    ...render(
      <AuthContext.Provider value={auth}>
        <RouterProvider router={router} />
      </AuthContext.Provider>,
    ),
  };
}
