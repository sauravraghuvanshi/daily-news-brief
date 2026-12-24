/** Turning alerts on for this device. Only ever started by a tap. */

import { call } from './api.ts';
import { recall, remember } from './local.ts';

/** `install` means an iPhone or iPad where the app isn't on the Home Screen yet. */
export type AlertState = 'on' | 'off' | 'blocked' | 'install' | 'none';

const isApple = (): boolean =>
  /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const isInstalled = (): boolean => matchMedia('(display-mode: standalone)').matches;

export async function alertState(devices: { id: string }[]): Promise<AlertState> {
  if (isApple() && !isInstalled()) return 'install';
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) return 'none';
  if (Notification.permission === 'denied') return 'blocked';
  const registration = await navigator.serviceWorker.getRegistration();
  const subscription = await registration?.pushManager.getSubscription();
  return subscription && devices.some((d) => d.id === recall('device', '')) ? 'on' : 'off';
}

function bytes(key: string): Uint8Array<ArrayBuffer> {
  const text = atob(key.replaceAll('-', '+').replaceAll('_', '/'));
  return Uint8Array.from(text, (letter) => letter.charCodeAt(0));
}

/** "Chrome on Android", so the list of devices makes sense later. */
export function deviceName(agent: string): string {
  const browser = /Edg/.test(agent)
    ? 'Edge'
    : /Firefox/.test(agent)
      ? 'Firefox'
      : /Chrome/.test(agent)
        ? 'Chrome'
        : 'Safari';
  const system = ['iPhone', 'iPad', 'Android', 'Windows', 'Mac', 'Linux'].find((name) => agent.includes(name));
  return system ? `${browser} on ${system}` : browser;
}

export async function turnOn(key: string): Promise<void> {
  if ((await Notification.requestPermission()) !== 'granted') {
    throw new Error('Alerts stay off, because the browser was told not to allow them.');
  }
  const registration = await navigator.serviceWorker.getRegistration();
  if (!registration) throw new Error("The app hasn't finished loading here. Reload the page and try again.");
  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: bytes(key),
  });
  const body = { subscription: subscription.toJSON(), label: deviceName(navigator.userAgent) };
  const { id } = await call<{ id: string }>('POST', '/api/devices', { body });
  remember('device', id);
}

/** Forgets a device. If it's this one, the browser stops listening too. */
export async function turnOff(id: string): Promise<void> {
  await call('DELETE', `/api/devices/${id}`);
  if (id !== recall('device', '')) return;
  remember('device', undefined);
  const registration = await navigator.serviceWorker.getRegistration();
  await (await registration?.pushManager.getSubscription())?.unsubscribe();
}
