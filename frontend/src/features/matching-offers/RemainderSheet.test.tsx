import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { RemainderSheet } from './RemainderSheet';

beforeEach(async () => {
  await changeLanguage('en');
});

it('keeps trying in one tap', async () => {
  const onChoose = vi.fn(async () => undefined);
  render(<RemainderSheet plates={40} onChoose={onChoose} />);
  expect(screen.getByText('No Site can take 40 Plates now')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Keep trying' }));
  expect(onChoose).toHaveBeenCalledWith('KEEP_TRYING', undefined);
});

it('discard needs a Reason', async () => {
  const onChoose = vi.fn(async () => undefined);
  render(<RemainderSheet plates={40} onChoose={onChoose} />);
  await userEvent.click(screen.getByRole('button', { name: 'Discard remaining Plates' }));
  const confirm = screen.getByRole('button', { name: 'Discard 40 Plates' });
  expect(confirm).toBeDisabled();
  await userEvent.type(screen.getByLabelText('Why discard?'), 'Spoiling');
  await userEvent.click(confirm);
  expect(onChoose).toHaveBeenCalledWith('DISCARD', 'Spoiling');
});

it('shows an error when sending fails', async () => {
  render(<RemainderSheet plates={40} onChoose={vi.fn().mockRejectedValue(new Error('x'))} />);
  await userEvent.click(screen.getByRole('button', { name: 'Keep trying' }));
  expect(await screen.findByRole('alert')).toBeInTheDocument();
});
