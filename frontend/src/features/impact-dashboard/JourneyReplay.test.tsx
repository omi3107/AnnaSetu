import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import '../../i18n';
import { fakeAuth } from '../../test/fakeAuth';
import { fakeImpactApi } from '../../test/impactFixtures';
import { AuthContext } from '../accounts-roles/AuthContext';
import { ImpactApiContext, type Journey } from './impactApi';
import { JourneyReplay } from './JourneyReplay';

const journey: Journey = {
  listingId: 'L1',
  donorType: 'CATERER',
  plates: 40,
  photoKey: 'photos/food.jpg',
  photoUrl: 'https://media.example/food.jpg',
  pickupArea: { id: 'rohini', name: { en: 'Rohini', hi: 'रोहिणी' } },
  siteArea: { id: 'karol-bagh', name: { en: 'Karol Bagh', hi: 'करोल बाग' } },
  steps: [
    { step: 'COOKED', at: '2026-12-18T12:00:00Z' },
    { step: 'LISTED', at: '2026-12-18T13:00:00Z' },
    { step: 'PICKED_UP', at: '2026-12-18T13:40:00Z' },
    { step: 'DELIVERED', at: '2026-12-18T14:20:00Z' },
  ],
  timeToPlateMinutes: 140,
  route: [
    [77.08, 28.74],
    [77.19, 28.65],
  ],
};

const lit = () => document.querySelectorAll('.im-step--lit').length;

afterEach(() => vi.useRealTimers());

test('reduced motion: whole timeline, photo and summary at once (criterion 11)', () => {
  render(<JourneyReplay journey={journey} webgl={false} reducedMotion />);
  expect(lit()).toBe(4);
  expect(screen.getByRole('img', { name: 'The donated food' })).toHaveAttribute('src', journey.photoUrl);
  expect(screen.getByText('Caterer in Rohini → shelter in Karol Bagh · 40 plates')).toBeInTheDocument();
  expect(screen.getByText('Cooked to delivered in 140 min')).toBeInTheDocument();
  expect(screen.getAllByRole('listitem')[0]).toHaveTextContent('17:30 Cooked');
});

test('playing: steps light up one by one, then the summary shows', () => {
  vi.useFakeTimers();
  render(<JourneyReplay journey={journey} webgl={false} reducedMotion={false} />);
  expect(lit()).toBe(1);
  expect(screen.queryByText(/40 plates/)).not.toBeInTheDocument();
  act(() => vi.advanceTimersByTime(3100));
  expect(lit()).toBe(3);
  act(() => vi.advanceTimersByTime(3000));
  expect(lit()).toBe(4);
  expect(screen.getByText(/40 plates/)).toBeInTheDocument();
});

test('only a Platform Admin can hide the journey', async () => {
  const impactApi = fakeImpactApi();
  const onHidden = vi.fn();
  const { unmount } = render(
    <AuthContext.Provider value={fakeAuth()}>
      <JourneyReplay journey={journey} webgl={false} reducedMotion />
    </AuthContext.Provider>,
  );
  expect(screen.queryByRole('button', { name: 'Hide this journey' })).not.toBeInTheDocument();
  unmount();
  render(
    <AuthContext.Provider value={fakeAuth({ activeRole: { role: 'PLATFORM_ADMIN' } })}>
      <ImpactApiContext.Provider value={impactApi}>
        <JourneyReplay journey={journey} webgl={false} reducedMotion onHidden={onHidden} />
      </ImpactApiContext.Provider>
    </AuthContext.Provider>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Hide this journey' }));
  expect(impactApi.hideJourney).toHaveBeenCalledWith('L1');
  expect(onHidden).toHaveBeenCalled();
});

describe('along', () => {
  it('walks the road route, not a straight jump', async () => {
    const { along } = await import('./JourneyReplay');
    const road: [number, number][] = [[0, 0], [0, 1], [1, 1]];
    expect(along(road, 0.5)).toEqual([0, 1]);
    expect(along(road, 0.25)).toEqual([0, 0.5]);
    expect(along(road, 1)).toEqual([1, 1]);
  });
});
