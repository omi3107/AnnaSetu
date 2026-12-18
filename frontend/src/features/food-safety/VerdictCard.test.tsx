import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import type { Assessment } from './types';
import { VerdictCard } from './VerdictCard';

// 22:00 IST = 16:30 UTC
const base: Assessment = {
  verdict: 'SAFE',
  reasons: [{ code: 'SET_BY', params: { dish: 'Dal' } }],
  safeUntil: '2026-12-19T16:30:00.000Z',
  setBy: 'Dal',
  expired: false,
  rulesVersion: 'safety_rules_v1',
};

describe('VerdictCard', () => {
  beforeEach(async () => {
    await changeLanguage('en');
  });

  it('shows a skeleton while the preview runs', () => {
    render(<VerdictCard status="loading" />);
    expect(screen.getByLabelText('Checking food safety…')).toHaveAttribute('aria-busy', 'true');
  });

  it('Safe: badge, Safe-until in IST and the Dish that set it', () => {
    render(<VerdictCard status="ready" assessment={base} />);
    expect(screen.getByText('Safe')).toBeInTheDocument();
    expect(screen.getByText('Safe until 22:00')).toBeInTheDocument();
    expect(screen.getByText('Set by Dal')).toBeInTheDocument();
    expect(screen.queryByRole('list')).not.toBeInTheDocument();
  });

  it('Caution: lists Reasons, including the worst-case assumption with its time', () => {
    render(
      <VerdictCard
        status="ready"
        assessment={{
          ...base,
          verdict: 'CAUTION',
          reasons: [
            { code: 'COOKED_TIME_ASSUMED', params: { hours: 2, assumedAt: '2026-12-19T13:30:00.000Z' } },
            { code: 'HOLDING_STATE_ASSUMED', params: { dishes: ['Dal', 'Roti'] } },
            ...base.reasons,
          ],
        }}
      />,
    );
    expect(screen.getByText('Caution')).toBeInTheDocument();
    const items = screen.getAllByRole('listitem').map((li) => li.textContent);
    expect(items).toEqual([
      'Cooked time not known, assumed 19:00',
      'How it is kept is not known (Dal, Roti): assumed room temperature',
    ]);
  });

  it('Unsafe and Expired: red badge, Discard List first, expired banner', () => {
    render(
      <VerdictCard
        status="ready"
        assessment={{
          ...base,
          verdict: 'UNSAFE',
          expired: true,
          reasons: [{ code: 'DISCARD_LIST', params: { dish: 'Fruit chaat' } }, { code: 'EXPIRED', params: {} }],
        }}
      />,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Time limit passed');
    expect(screen.getByText('Unsafe')).toBeInTheDocument();
    expect(screen.getAllByRole('listitem')[0]).toHaveTextContent('Fruit chaat is on the FSSAI Discard List');
  });

  it('Preview failed: message and Retry', async () => {
    const onRetry = vi.fn();
    render(<VerdictCard status="error" onRetry={onRetry} />);
    expect(screen.getByRole('alert')).toHaveTextContent("Couldn't check safety");
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it('Shortened: shows old and new Safe-until', () => {
    render(
      <VerdictCard
        status="ready"
        assessment={base}
        shortened={{ from: '2026-12-19T16:30:00.000Z', to: '2026-12-19T14:30:00.000Z' }}
      />,
    );
    expect(screen.getByRole('status')).toHaveTextContent('Safe-until moved earlier at pickup: 22:00 → 20:00');
  });

  it('renders Reasons in Hindi', async () => {
    await changeLanguage('hi');
    render(
      <VerdictCard
        status="ready"
        assessment={{ ...base, verdict: 'CAUTION', reasons: [{ code: 'HIGH_RISK_ROOM_TEMP', params: { dish: 'दाल' } }] }}
      />,
    );
    expect(screen.getByText('सावधानी')).toBeInTheDocument();
    expect(screen.getByText('दाल कमरे के तापमान पर जल्दी खराब होता है')).toBeInTheDocument();
    expect(screen.getByText('22:00 तक सुरक्षित')).toBeInTheDocument();
  });
});
