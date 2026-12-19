import type { ApiClient } from '../api';

/** Web Push on this device (D90). The service worker shows pushes (`public/push-sw.js`). */
export type PushState = 'unsupported' | 'default' | 'granted' | 'denied';

const SUBSCRIPTION_KEY = 'annasetu.pushSubscriptionId';
const ASKED_KEY = 'annasetu.pushAsked';

export function pushState(): PushState {
  if (typeof window === 'undefined' || !('Notification' in window)) return 'unsupported';
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) return 'unsupported';
  return Notification.permission as PushState;
}

/** VAPID public key (base64url) → bytes for `pushManager.subscribe`. */
export function vapidKeyBytes(base64url: string): Uint8Array {
  const pad = '='.repeat((4 - (base64url.length % 4)) % 4);
  const raw = atob((base64url + pad).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

const storage = {
  get: (k: string) => {
    try {
      return localStorage.getItem(k);
    } catch {
      return null;
    }
  },
  set: (k: string, v: string | null) => {
    try {
      if (v === null) localStorage.removeItem(k);
      else localStorage.setItem(k, v);
    } catch {
      // Storage blocked: nothing to remember.
    }
  },
};

export const pushAsked = () => storage.get(ASKED_KEY) === '1';
export const markPushAsked = () => storage.set(ASKED_KEY, '1');

/**
 * Ask permission (only from a user tap), subscribe this device and register it.
 * Returns the resulting permission state.
 */
export async function enablePush(api: ApiClient, vapidPublicKey: string | undefined): Promise<PushState> {
  if (pushState() === 'unsupported' || !vapidPublicKey) return 'unsupported';
  markPushAsked();
  const permission = (await Notification.requestPermission()) as PushState;
  if (permission !== 'granted') return permission;
  const registration = await navigator.serviceWorker.ready;
  const subscription =
    (await registration.pushManager.getSubscription()) ??
    (await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: vapidKeyBytes(vapidPublicKey) as BufferSource,
    }));
  const body = subscription.toJSON();
  const out = await api.post<{ subscriptionId: string }>('/me/push-subscriptions', {
    endpoint: body.endpoint,
    keys: body.keys,
  });
  storage.set(SUBSCRIPTION_KEY, out.subscriptionId);
  return 'granted';
}

/** On sign-out: delete this device's subscription so pushes stop here (criterion 9). */
export async function forgetPushDevice(api: ApiClient): Promise<void> {
  const id = storage.get(SUBSCRIPTION_KEY);
  if (!id) return;
  try {
    await api.delete(`/me/push-subscriptions/${encodeURIComponent(id)}`);
  } finally {
    storage.set(SUBSCRIPTION_KEY, null);
    try {
      const registration = await navigator.serviceWorker?.getRegistration();
      await (await registration?.pushManager.getSubscription())?.unsubscribe();
    } catch {
      // Browser subscription already gone.
    }
  }
}
