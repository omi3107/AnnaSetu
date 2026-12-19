import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { vi } from 'vitest';
import '../../i18n';
import { fakeImpactApi } from '../../test/impactFixtures';
import { type ImpactApi, ImpactApiContext, type MyImpact } from './impactApi';
import { ImpactSummary } from './ImpactSummary';
import { MyImpactPage } from './MyImpactPage';

const totals = {
  mealsServed: 40,
  estimatedKg: 16,
  pctWithinSafeTime: 100,
  platesListed: 100,
  platesDelivered: 40,
  platesServed: 0,
  platesDiscarded: 5,
  platesOutcomeNotRecorded: 40,
};

function mine(over: Partial<MyImpact>): MyImpact {
  return { role: 'DONOR', period: 'WEEK', from: '2026-12-12', to: '2026-12-18', totals, updatedAt: '2026-12-18T16:00:00Z', ...over };
}

function renderWith(impactApi: ImpactApi, ui = <MyImpactPage />) {
  return render(
    <MemoryRouter>
      <ImpactApiContext.Provider value={impactApi}>{ui}</ImpactApiContext.Provider>
    </MemoryRouter>,
  );
}

test('Donor: own tiles and each Listing outcome with Reasons', async () => {
  const listings = [
    { listingId: '01JLISTING000000000ABC123', confirmedAt: '2026-12-18T13:00:00Z', state: 'OPEN', plates: 100, delivered: 40, served: 30, notRecorded: 0, discarded: 10, reasons: ['Spilled'] },
  ];
  const me = vi.fn(async () => mine({ listings }));
  const impactApi = fakeImpactApi({ me });
  renderWith(impactApi);
  const item = await screen.findByRole('listitem', { name: 'Listing ABC123' });
  expect(item).toHaveTextContent('Delivered 40 · served 30 · not recorded 0 · discarded 10');
  expect(item).toHaveTextContent('Reasons: Spilled');
  expect(within(screen.getByRole('listitem', { name: 'Meals served' })).getByText('40')).toBeInTheDocument();
  expect(me).toHaveBeenCalledWith('WEEK');
  expect(impactApi.safetyMetrics).not.toHaveBeenCalled(); // D51: admin only
});

test('Org Admin: per Site and Meal Service table and trend', async () => {
  const sites = [{ siteId: 'S1', name: 'Dwarka Site 3', area: 'Dwarka', mealsServed: 40, mealServices: [{ mealServiceId: 'ms', name: 'Dinner', mealsServed: 40 }], headcount: 100, platesReceived: 40 }];
  const trend = [{ date: '2026-12-18', headcount: 100, platesReceived: 40 }];
  renderWith(fakeImpactApi({ me: vi.fn(async () => mine({ role: 'ORG_ADMIN', sites, trend })) }));
  const row = await screen.findByRole('row', { name: /Dwarka Site 3/ });
  expect(row).toHaveTextContent('40 (Dinner 40)');
  expect(row).toHaveTextContent('40 / 100');
  expect(screen.getByText('40 plates for 100 people')).toBeInTheDocument();
});

test('Platform Admin: fairness by area', async () => {
  const fairness = [{ areaId: 'dwarka', areaName: { en: 'Dwarka', hi: 'द्वारका' }, mealService: 'Dinner', headcount: 70, fed: 35, pctFed: 50 }];
  renderWith(fakeImpactApi({ me: vi.fn(async () => mine({ role: 'PLATFORM_ADMIN', fairness })) }));
  expect(await screen.findByRole('heading', { name: 'Fairness by area' })).toBeInTheDocument();
  expect(screen.getByRole('row', { name: /Dwarka · Dinner/ })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Safety metrics' })).toBeInTheDocument();
});

test('empty: first meal prompt; error: retry', async () => {
  const zero = { ...totals, mealsServed: 0, platesListed: 0, estimatedKg: 0 };
  renderWith(fakeImpactApi({ me: vi.fn(async () => mine({ role: 'VOLUNTEER', totals: zero })) }));
  expect(await screen.findByText('Your first meal will show here.')).toBeInTheDocument();
});

test('error shows retry', async () => {
  renderWith(fakeImpactApi({ me: vi.fn(async () => Promise.reject(new Error('x'))) }));
  expect(await screen.findByRole('alert')).toBeInTheDocument();
});

test('home summary shows this week', async () => {
  const me = vi.fn(async () => mine({ role: 'SITE_INCHARGE' }));
  renderWith(fakeImpactApi({ me }), <ImpactSummary />);
  expect(await screen.findByText('40 meals served · about 16 kg of food (estimate)')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'See my impact' })).toHaveAttribute('href', '/impact/me');
});
