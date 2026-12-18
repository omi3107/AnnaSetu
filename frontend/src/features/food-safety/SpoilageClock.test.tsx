import { act, render, screen } from '@testing-library/react';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { SpoilageClock } from './SpoilageClock';

// Confirmed 18:00 IST (12:30 UTC), Safe-until 22:00 IST (16:30 UTC).
const START = '2026-12-19T12:30:00.000Z';
const SAFE_UNTIL = '2026-12-19T16:30:00.000Z';

function clock() {
  return screen.getByRole('timer');
}

describe('SpoilageClock', () => {
  beforeEach(async () => {
    await changeLanguage('en');
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] });
    vi.setSystemTime(new Date('2026-12-19T13:00:00.000Z'));
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it('counts down on the device and changes colour as time runs out', () => {
    render(<SpoilageClock safeUntil={SAFE_UNTIL} startedAt={START} online />);
    expect(clock()).toHaveTextContent('3:30 left');
    expect(clock()).toHaveClass('fs-clock--normal');

    act(() => vi.advanceTimersByTime(90 * 60_000)); // 2:00 left = 50 %
    expect(clock()).toHaveTextContent('2:00 left');
    expect(clock()).toHaveClass('fs-clock--amber');

    act(() => vi.advanceTimersByTime(105 * 60_000)); // 15 min left
    expect(clock()).toHaveTextContent('0:15 left');
    expect(clock()).toHaveClass('fs-clock--red');
    expect(clock()).toHaveTextContent('Serve or discard soon');

    act(() => vi.advanceTimersByTime(22 * 60_000)); // 7 min past
    expect(clock()).toHaveTextContent('Expired 7 min ago');
    expect(clock()).toHaveClass('fs-clock--expired');
  });

  it('uses server time, not the device clock', () => {
    // Device is 30 min behind the server.
    render(<SpoilageClock safeUntil={SAFE_UNTIL} startedAt={START} serverOffsetMs={30 * 60_000} online />);
    expect(clock()).toHaveTextContent('3:00 left');
  });

  it('stops at Delivery', () => {
    render(
      <SpoilageClock safeUntil={SAFE_UNTIL} startedAt={START} deliveredAt="2026-12-19T14:00:00.000Z" online />,
    );
    expect(clock()).toHaveTextContent('Delivered at 19:30');
    act(() => vi.advanceTimersByTime(5 * 60 * 60_000));
    expect(clock()).toHaveTextContent('Delivered at 19:30');
    expect(clock()).toHaveClass('fs-clock--stopped');
  });

  it('keeps counting offline and shows when it last synced', () => {
    render(
      <SpoilageClock safeUntil={SAFE_UNTIL} startedAt={START} online={false} lastSyncedAt="2026-12-19T12:55:00.000Z" />,
    );
    expect(clock()).toHaveTextContent('last synced 18:25');
    act(() => vi.advanceTimersByTime(60_000));
    expect(clock()).toHaveTextContent('3:29 left');
  });

  it('renders in Hindi', async () => {
    await changeLanguage('hi');
    render(<SpoilageClock safeUntil={SAFE_UNTIL} startedAt={START} online />);
    expect(clock()).toHaveTextContent('3:30 बचे हैं');
  });
});
