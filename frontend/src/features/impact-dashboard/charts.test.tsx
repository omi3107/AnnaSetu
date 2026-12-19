import { render, screen, within } from '@testing-library/react';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { FestiveCalendar, FunnelChart, HungerGapChart } from './charts';
import { ImpactDashboardPage } from './ImpactDashboardPage';
import { type ImpactApi, ImpactApiContext, type ViewResponses } from './impactApi';
import { fakeImpactApi } from '../../test/impactFixtures';

afterEach(() => changeLanguage('en'));

const rows = [
  { areaId: 'dwarka', areaName: { en: 'Dwarka', hi: 'द्वारका' }, mealService: 'Dinner', headcount: 70, fed: 35, pctFed: 50 },
];

test('hunger gap rows carry their numbers as text', async () => {
  render(<HungerGapChart rows={rows} />);
  const row = screen.getByRole('row', { name: /Dwarka · Dinner/ });
  expect(within(row).getByText(/50% · 35 of 70 people/)).toBeInTheDocument();
  await changeLanguage('hi');
});

test('funnel shows not recorded separately from served', () => {
  render(<FunnelChart funnel={{ listed: 100, delivered: 40, served: 0, notRecorded: 40, discarded: 5 }} />);
  expect(within(screen.getByRole('row', { name: /Not recorded yet/ })).getByText('40 plates')).toBeInTheDocument();
  expect(within(screen.getByRole('row', { name: /^Served/ })).getByText('0 plates')).toBeInTheDocument();
  expect(within(screen.getByRole('row', { name: /Discarded/ })).getByText('5 plates')).toBeInTheDocument();
});

test('calendar has a text alternative listing days with meals', () => {
  render(
    <FestiveCalendar
      days={[
        { date: '2026-12-17', mealsServed: 0 },
        { date: '2026-12-18', mealsServed: 40 },
      ]}
    />,
  );
  const table = screen.getByRole('table', { name: 'Festive calendar' });
  expect(within(table).getAllByRole('row')).toHaveLength(1);
  expect(within(table).getByText('18 Dec: 40 meals')).toBeInTheDocument();
});

function views(over: Partial<{ [V in keyof ViewResponses]: () => Promise<ViewResponses[V]> }>): ImpactApi['view'] {
  return vi.fn((name: keyof ViewResponses) => (over[name] ? over[name]!() : new Promise(() => {}))) as ImpactApi['view'];
}

test('each view shows loading, then empty or error states', async () => {
  const view = views({
    'hunger-gap': async () => ({ period: 'TODAY', rows: [], updatedAt: '' }),
    funnel: async () => {
      throw new Error('down');
    },
  });
  render(
    <ImpactApiContext.Provider value={fakeImpactApi({ view })}>
      <ImpactDashboardPage />
    </ImpactApiContext.Provider>,
  );
  expect(await screen.findByText('Headcounts appear once shelters enter them.')).toBeInTheDocument();
  const funnel = screen.getByRole('region', { name: 'Food saved vs lost' });
  expect(await within(funnel).findByRole('alert')).toHaveTextContent("This view couldn't load.");
  const calendar = screen.getByRole('region', { name: 'Festive calendar' });
  expect(within(calendar).getByLabelText('Loading this view')).toHaveAttribute('aria-busy', 'true');
  expect(within(calendar).getByText(/darker means more meals/)).toBeInTheDocument();
});
