import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { FssaiLabel } from './FssaiLabel';
import type { FssaiLabelData } from './types';

const label: FssaiLabelData = {
  listingRef: 'ABCDEF',
  foods: [
    { name: 'Dal makhani', diet: 'VEG', allergens: ['milk'] },
    { name: 'Chicken curry', diet: 'NON_VEG', allergens: [] },
  ],
  preparedAt: '2026-12-19T12:30:00.000Z',
  preparedAtAssumed: false,
  lastConsumptionAt: '2026-12-19T16:30:00.000Z',
  rulesVersion: 'safety_rules_v1',
  updatedAfterPickup: false,
  source: { name: 'Sharma Caterers', area: 'Karol Bagh' },
};

describe('FssaiLabel', () => {
  beforeEach(async () => {
    await changeLanguage('en');
  });

  it('shows every field in English', () => {
    render(<FssaiLabel status="ready" label={label} />);
    const card = screen.getByRole('article', { name: 'FSSAI Label' });
    expect(card).toHaveTextContent('Dal makhani · Veg · Allergens: milk');
    expect(card).toHaveTextContent('Chicken curry · Non-veg · Allergens: None');
    expect(card).toHaveTextContent('Sharma Caterers, Karol Bagh');
    expect(card).toHaveTextContent(/Date of preparation.*18:00/);
    expect(card).toHaveTextContent(/Last date of consumption.*22:00/);
    expect(card).toHaveTextContent('ABCDEF');
    expect(card).not.toHaveTextContent('Updated after pickup');
  });

  it('marks an unknown Cooked Time as assumed', () => {
    render(<FssaiLabel status="ready" label={{ ...label, preparedAtAssumed: true }} />);
    expect(screen.getByText(/^Not known, assumed .*18:00/)).toBeInTheDocument();
  });

  it('shows "Updated after pickup" after a Reassessment', () => {
    render(<FssaiLabel status="ready" label={{ ...label, updatedAfterPickup: true }} />);
    expect(screen.getByText('Updated after pickup')).toBeInTheDocument();
  });

  it('prints', async () => {
    const print = vi.spyOn(window, 'print').mockImplementation(() => {});
    render(<FssaiLabel status="ready" label={label} />);
    await userEvent.click(screen.getByRole('button', { name: 'Print label' }));
    expect(print).toHaveBeenCalledOnce();
  });

  it('error state with Retry', async () => {
    const onRetry = vi.fn();
    render(<FssaiLabel status="error" onRetry={onRetry} />);
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it('renders in Hindi', async () => {
    await changeLanguage('hi');
    render(<FssaiLabel status="ready" label={{ ...label, preparedAtAssumed: true }} />);
    const card = screen.getByRole('article', { name: 'FSSAI लेबल' });
    expect(card).toHaveTextContent('Dal makhani · शाकाहारी');
    expect(card).toHaveTextContent('खाने की आख़िरी तारीख');
    expect(card).toHaveTextContent(/पता नहीं, .* माना गया/);
  });
});
