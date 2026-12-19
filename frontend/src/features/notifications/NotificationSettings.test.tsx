import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import type { PushState } from '../../lib/push';
import { fakeAuth, makeMe } from '../../test/fakeAuth';
import { AuthContext, type AuthValue } from '../accounts-roles/AuthContext';
import { NotificationSettings } from './NotificationSettings';

beforeEach(async () => {
  await changeLanguage('en');
});

function show(push: PushState, auth: AuthValue = fakeAuth(), enable = vi.fn()) {
  render(
    <AuthContext.Provider value={auth}>
      <NotificationSettings initialPushState={push} enable={enable} />
    </AuthContext.Provider>,
  );
  return { auth, enable };
}

it('turns email off and saves (criterion 7)', async () => {
  const { auth } = show('granted');
  expect(screen.getByText('Alerts always show in the app.')).toBeInTheDocument();
  expect(screen.getByText(/confirm the email/)).toBeInTheDocument();
  await userEvent.click(screen.getByLabelText('Email for urgent alerts'));
  expect(auth.setNotificationPrefs).toHaveBeenCalledWith({ email: false, push: true });
  expect(await screen.findByRole('status')).toHaveTextContent('Saved.');
});

it('turns push off and saves', async () => {
  const { auth } = show('granted');
  await userEvent.click(screen.getByLabelText('Phone notifications for urgent alerts'));
  expect(auth.setNotificationPrefs).toHaveBeenCalledWith({ email: true, push: false });
});

it('shows a save error', async () => {
  const auth = fakeAuth({ setNotificationPrefs: vi.fn(async () => Promise.reject(new Error('x'))) });
  show('granted', auth);
  await userEvent.click(screen.getByLabelText('Email for urgent alerts'));
  expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't save");
});

it('offers to allow push when not granted yet', async () => {
  const enable = vi.fn(async () => 'granted' as PushState);
  show('default', fakeAuth(), enable);
  await userEvent.click(screen.getByRole('button', { name: 'Allow notifications' }));
  expect(enable).toHaveBeenCalledOnce();
  expect(screen.queryByRole('button', { name: 'Allow notifications' })).toBeNull();
});

it('explains how to unblock push', () => {
  show('denied');
  expect(screen.getByText(/browser settings/)).toBeInTheDocument();
});

it('explains when the browser cannot push', () => {
  show('unsupported');
  expect(screen.getByText(/install the app or use email/)).toBeInTheDocument();
});

it('hides the email-confirm hint when email is off', () => {
  show('granted', fakeAuth({ me: makeMe({ notificationPrefs: { email: false, push: false } }) }));
  expect(screen.queryByText(/confirm the email/)).toBeNull();
});
