import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { ConflictError, ServerError } from '../../lib/api';
import { DecisionSheet } from './DecisionSheet';

const ok = () => vi.fn().mockResolvedValue(undefined);

describe('DecisionSheet', () => {
  beforeEach(async () => {
    await changeLanguage('en');
  });

  it('Safe: "I accept" sends an accept without a Reason', async () => {
    const onDecide = ok();
    render(<DecisionSheet verdict="SAFE" expired={false} onDecide={onDecide} online />);
    await userEvent.click(screen.getByRole('button', { name: 'I accept' }));
    expect(onDecide).toHaveBeenCalledWith({ decision: 'ACCEPT' });
  });

  it('reject needs a Reason: preset or own words', async () => {
    const onDecide = ok();
    const user = userEvent.setup();
    render(<DecisionSheet verdict="CAUTION" expired={false} onDecide={onDecide} online />);
    await user.click(screen.getByRole('button', { name: 'I reject' }));
    const confirm = screen.getByRole('button', { name: 'Reject with this Reason' });
    expect(confirm).toBeDisabled();

    await user.click(screen.getByRole('radio', { name: 'Other (write it)' }));
    expect(confirm).toBeDisabled();
    await user.type(screen.getByRole('textbox'), 'Shelter is closed tonight');
    await user.click(confirm);
    expect(onDecide).toHaveBeenCalledWith({ decision: 'REJECT', reason: 'Shelter is closed tonight' });
  });

  it('sends a preset Reason code', async () => {
    const onDecide = ok();
    const user = userEvent.setup();
    render(<DecisionSheet verdict="SAFE" expired={false} onDecide={onDecide} online />);
    await user.click(screen.getByRole('button', { name: 'I reject' }));
    await user.click(screen.getByRole('radio', { name: 'Too little time left' }));
    await user.click(screen.getByRole('button', { name: 'Reject with this Reason' }));
    expect(onDecide).toHaveBeenCalledWith({ decision: 'REJECT', reason: 'TOO_LITTLE_TIME' });
  });

  it.each([
    ['Unsafe', 'UNSAFE', false],
    ['Expired', 'SAFE', true],
  ] as const)('%s: warning, and accept needs a Reason', async (_n, verdict, expired) => {
    const onDecide = ok();
    const user = userEvent.setup();
    render(<DecisionSheet verdict={verdict} expired={expired} onDecide={onDecide} online />);
    expect(screen.getByRole('note')).toHaveTextContent('To accept it, give a Reason');
    await user.click(screen.getByRole('button', { name: 'I accept' }));
    expect(onDecide).not.toHaveBeenCalled();
    const confirm = screen.getByRole('button', { name: 'Accept with this Reason' });
    expect(confirm).toBeDisabled();
    await user.type(screen.getByRole('textbox'), 'Serving within 10 minutes');
    await user.click(confirm);
    expect(onDecide).toHaveBeenCalledWith({ decision: 'ACCEPT', reason: 'Serving within 10 minutes' });
  });

  it('Submitting: buttons disabled while the request runs', async () => {
    let finish: () => void = () => {};
    const onDecide = vi.fn(() => new Promise<void>((r) => (finish = r)));
    render(<DecisionSheet verdict="SAFE" expired={false} onDecide={onDecide} online />);
    await userEvent.click(screen.getByRole('button', { name: 'I accept' }));
    expect(screen.getByRole('button', { name: 'I accept' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'I reject' })).toBeDisabled();
    finish();
  });

  it('Conflict (409): "Someone already acted" and refresh', async () => {
    const onRefresh = vi.fn();
    const onDecide = vi.fn().mockRejectedValue(new ConflictError({ status: 409, code: 'SHARE_NOT_OFFERED', message: '' }));
    render(<DecisionSheet verdict="SAFE" expired={false} onDecide={onDecide} onRefresh={onRefresh} online />);
    await userEvent.click(screen.getByRole('button', { name: 'I accept' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Someone already acted on this.');
    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
    expect(onRefresh).toHaveBeenCalledOnce();
  });

  it('Error: message and Retry sends the same Decision again', async () => {
    const onDecide = vi
      .fn()
      .mockRejectedValueOnce(new ServerError({ status: 500, code: 'INTERNAL', message: '' }))
      .mockResolvedValueOnce(undefined);
    const user = userEvent.setup();
    render(<DecisionSheet verdict="SAFE" expired={false} onDecide={onDecide} online />);
    await user.click(screen.getByRole('button', { name: 'I reject' }));
    await user.click(screen.getByRole('radio', { name: 'Looks or smells spoiled' }));
    await user.click(screen.getByRole('button', { name: 'Reject with this Reason' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Nothing is lost.');
    await user.click(screen.getByRole('button', { name: 'Try again' }));
    expect(onDecide).toHaveBeenLastCalledWith({ decision: 'REJECT', reason: 'LOOKS_SPOILED' });
    expect(onDecide).toHaveBeenCalledTimes(2);
  });

  it('Offline: "Connect to decide", no buttons', () => {
    render(<DecisionSheet verdict="SAFE" expired={false} onDecide={ok()} online={false} />);
    expect(screen.getByRole('status')).toHaveTextContent('Connect to decide');
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('renders in Hindi', async () => {
    await changeLanguage('hi');
    render(<DecisionSheet verdict="SAFE" expired={false} onDecide={ok()} online />);
    expect(screen.getByRole('button', { name: 'मुझे स्वीकार है' })).toBeInTheDocument();
  });
});
