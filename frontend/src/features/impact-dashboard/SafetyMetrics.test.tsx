import { render, screen } from '@testing-library/react';
import { vi } from 'vitest';
import '../../i18n';
import { fakeImpactApi } from '../../test/impactFixtures';
import { type ImpactApi, ImpactApiContext } from './impactApi';
import { SafetyMetrics } from './SafetyMetrics';

const data = {
  period: 'WEEK' as const,
  from: '2026-12-12',
  to: '2026-12-18',
  verdictCounts: { safe: 8, caution: 3, unsafe: 1 },
  unsafeAccepted: 1,
  rejections: [{ step: 'PICKUP', reason: 'cold', count: 2 }],
  discards: [],
  outcomeNotRecorded: 40,
  updatedAt: '2026-12-18T16:00:00Z',
};

const renderWith = (api: ImpactApi) =>
  render(
    <ImpactApiContext.Provider value={api}>
      <SafetyMetrics period="WEEK" />
    </ImpactApiContext.Provider>,
  );

test('verdict mix, counts and reasons as text', async () => {
  const safetyMetrics = vi.fn(async () => data);
  renderWith(fakeImpactApi({ safetyMetrics }));
  expect(await screen.findByText('Safe: 8')).toBeInTheDocument();
  expect(screen.getByText('Unsafe: 1')).toBeInTheDocument();
  expect(screen.getByRole('row', { name: /At pickup cold 2/ })).toBeInTheDocument();
  expect(screen.getByText('None in this period.')).toBeInTheDocument();
  expect(screen.getByText('40')).toBeInTheDocument();
  expect(safetyMetrics).toHaveBeenCalledWith('WEEK');
});

test('loading and error states', async () => {
  const { unmount } = renderWith(fakeImpactApi());
  expect(screen.getByLabelText('Loading this view')).toHaveAttribute('aria-busy', 'true');
  unmount();
  renderWith(fakeImpactApi({ safetyMetrics: vi.fn(async () => Promise.reject(new Error('403'))) }));
  expect(await screen.findByRole('alert')).toHaveTextContent("This view couldn't load.");
});
