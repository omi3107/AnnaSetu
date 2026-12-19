import { render } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import '../i18n';
import { AppProviders } from '../app/providers/AppProviders';
import { routes } from '../app/routes';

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

export function renderRoute(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  return {
    router,
    ...render(
      <AppProviders>
        <RouterProvider router={router} />
      </AppProviders>,
    ),
  };
}
