import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { ImpactDashboardPage } from './ImpactDashboardPage';
import { type ImpactApi, ImpactApiContext } from './impactApi';
import { fakeImpactApi, publicImpact } from '../../test/impactFixtures';

const NOW = Date.parse('2026-12-18T16:00:00Z');

function renderPage(impactApi: ImpactApi) {
  return render(
    <ImpactApiContext.Provider value={impactApi}>
      <ImpactDashboardPage now={() => NOW} />
    </ImpactApiContext.Provider>,
  );
}

afterEach(() => changeLanguage('en'));

test('shows skeleton tiles while loading, then the headline tiles', async () => {
  renderPage(fakeImpactApi());
  expect(screen.getByLabelText('Loading impact numbers')).toHaveAttribute('aria-busy', 'true');
  const meals = await screen.findByRole('listitem', { name: 'Meals served' });
  expect(within(meals).getByText('1,240')).toBeInTheDocument();
  const kg = screen.getByRole('listitem', { name: 'Food rescued (kg)' });
  expect(within(kg).getByText('estimate')).toBeInTheDocument(); // D48
  expect(within(screen.getByRole('listitem', { name: 'Served within safe time' })).getByText('97%')).toBeInTheDocument();
  expect(screen.getByText(/confirmed by its in-charge/)).toBeInTheDocument(); // what this means
  expect(screen.queryByText(/Updated/)).not.toBeInTheDocument();
});

test('period chips reload the tiles for that period', async () => {
  const impactApi = fakeImpactApi();
  renderPage(impactApi);
  await screen.findByText('1,240');
  await userEvent.click(screen.getByRole('button', { name: 'This week' }));
  expect(screen.getByRole('button', { name: 'This week' })).toHaveAttribute('aria-pressed', 'true');
  await waitFor(() => expect(impactApi.tiles).toHaveBeenLastCalledWith('WEEK'));
});

test('no data for the period offers This winter', async () => {
  const empty = { mealsServed: 0, estimatedKg: 0, pctWithinSafeTime: null };
  const impactApi = fakeImpactApi({ tiles: vi.fn(async () => publicImpact({ tiles: empty })) });
  renderPage(impactApi);
  expect(await screen.findByText('No meals yet today')).toBeInTheDocument();
  expect(within(screen.getByRole('listitem', { name: 'Served within safe time' })).getByText('—')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Show this winter' }));
  await waitFor(() => expect(impactApi.tiles).toHaveBeenLastCalledWith('WINTER'));
});

test('stale numbers say when they were updated', async () => {
  renderPage(fakeImpactApi({ tiles: vi.fn(async () => publicImpact({ updatedAt: '2026-12-18T15:50:00Z' })) }));
  expect(await screen.findByText('Updated 21:20')).toBeInTheDocument();
});

test('error shows a friendly message and retry, keeping the last numbers', async () => {
  const tiles = vi.fn(async () => publicImpact());
  renderPage(fakeImpactApi({ tiles }));
  await screen.findByText('1,240');
  tiles.mockRejectedValueOnce(new Error('down'));
  await userEvent.click(screen.getByRole('button', { name: 'This week' }));
  expect(await screen.findByRole('alert')).toHaveTextContent("couldn't load");
  await userEvent.click(screen.getByRole('button', { name: 'This week' }));
  await userEvent.click(screen.getByRole('button', { name: /try again|retry/i }));
  expect(await screen.findByText('1,240')).toBeInTheDocument();
});

test('works in Hindi', async () => {
  await changeLanguage('hi');
  renderPage(fakeImpactApi());
  expect(await screen.findByRole('listitem', { name: 'परोसे गए भोजन' })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'इस सर्दी' })).toBeInTheDocument();
  expect(screen.getByText('अनुमान')).toBeInTheDocument();
});
