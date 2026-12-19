import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import '../../i18n';
import { enablePush, forgetPushDevice, pushAsked, vapidKeyBytes } from '../../lib/push';
import type { ApiClient } from '../../lib/api';
import { PushPrompt } from './PushPrompt';

function fakeBrowser(permission: NotificationPermission, requestResult: NotificationPermission = 'granted') {
  const subscription = {
    toJSON: () => ({ endpoint: 'https://push.example/abc', keys: { p256dh: 'k', auth: 'a' } }),
    unsubscribe: vi.fn().mockResolvedValue(true),
  };
  const pushManager = {
    getSubscription: vi.fn().mockResolvedValue(null),
    subscribe: vi.fn().mockResolvedValue(subscription),
  };
  const registration = { pushManager };
  vi.stubGlobal('Notification', { permission, requestPermission: vi.fn().mockResolvedValue(requestResult) });
  vi.stubGlobal('PushManager', function PushManager() {});
  Object.defineProperty(navigator, 'serviceWorker', {
    configurable: true,
    value: { ready: Promise.resolve(registration), getRegistration: () => Promise.resolve(registration) },
  });
  return { pushManager, subscription };
}

function fakeApi() {
  return {
    get: vi.fn(),
    put: vi.fn(),
    post: vi.fn().mockResolvedValue({ subscriptionId: 'sub-1' }),
    delete: vi.fn().mockResolvedValue(undefined),
  } as unknown as ApiClient & { post: ReturnType<typeof vi.fn>; delete: ReturnType<typeof vi.fn> };
}

beforeEach(() => localStorage.clear());
afterEach(() => {
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, 'serviceWorker');
});

describe('PushPrompt', () => {
  it('asks only after a tap and hides once granted', async () => {
    fakeBrowser('default');
    const enable = vi.fn().mockResolvedValue('granted');
    render(<PushPrompt enable={enable} />);
    expect(enable).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: /allow/i }));
    expect(enable).toHaveBeenCalledOnce();
    await waitFor(() => expect(screen.queryByRole('button', { name: /allow/i })).toBeNull());
  });

  it('stays quiet after "Not now"', async () => {
    fakeBrowser('default');
    const { unmount } = render(<PushPrompt enable={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: /not now/i }));
    expect(screen.queryByRole('button', { name: /allow/i })).toBeNull();
    expect(pushAsked()).toBe(true);
    unmount();
    render(<PushPrompt enable={vi.fn()} />);
    expect(screen.queryByRole('button', { name: /allow/i })).toBeNull();
  });

  it('explains how to unblock when permission was denied', () => {
    fakeBrowser('denied');
    render(<PushPrompt enable={vi.fn()} />);
    expect(screen.getByRole('status')).toBeInTheDocument();
  });

  it('shows nothing when push is unsupported or already granted', () => {
    const { container, unmount } = render(<PushPrompt enable={vi.fn()} />);
    expect(container).toBeEmptyDOMElement();
    unmount();
    fakeBrowser('granted');
    const again = render(<PushPrompt enable={vi.fn()} />);
    expect(again.container).toBeEmptyDOMElement();
  });
});

describe('push device', () => {
  it('subscribes and registers the device when granted', async () => {
    const { pushManager } = fakeBrowser('default', 'granted');
    const api = fakeApi();
    await expect(enablePush(api, 'AQAB')).resolves.toBe('granted');
    expect(pushManager.subscribe).toHaveBeenCalledWith(expect.objectContaining({ userVisibleOnly: true }));
    expect(api.post).toHaveBeenCalledWith('/me/push-subscriptions', {
      endpoint: 'https://push.example/abc',
      keys: { p256dh: 'k', auth: 'a' },
    });
  });

  it('registers nothing when the person declines', async () => {
    fakeBrowser('default', 'denied');
    const api = fakeApi();
    await expect(enablePush(api, 'AQAB')).resolves.toBe('denied');
    expect(api.post).not.toHaveBeenCalled();
  });

  it('deletes the subscription on sign-out (criterion 9)', async () => {
    const { subscription, pushManager } = fakeBrowser('default', 'granted');
    const api = fakeApi();
    await enablePush(api, 'AQAB');
    pushManager.getSubscription.mockResolvedValue(subscription);
    await forgetPushDevice(api);
    expect(api.delete).toHaveBeenCalledWith('/me/push-subscriptions/sub-1');
    expect(subscription.unsubscribe).toHaveBeenCalled();
    api.delete.mockClear();
    await forgetPushDevice(api);
    expect(api.delete).not.toHaveBeenCalled();
  });

  it('decodes a base64url VAPID key', () => {
    expect(Array.from(vapidKeyBytes('AQAB'))).toEqual([1, 0, 1]);
  });
});
