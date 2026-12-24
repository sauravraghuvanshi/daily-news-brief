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

const pause = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));

/** The browser's own alert service can refuse or stall for a moment. Asking again usually works. */
async function subscribe({ pushManager }: ServiceWorkerRegistration, key: string): Promise<PushSubscription> {
  for (let tries = 3; ; tries--) {
    const asked = pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes(key) });
    const stalled = pause(15_000).then(() => Promise.reject(new Error('It took too long.')));
    try {
      return await Promise.race([asked, stalled]);
    } catch (problem) {
      if (problem instanceof DOMException && problem.name === 'NotAllowedError') throw new Error(REFUSED, { cause: problem });
      if (tries === 1) throw new Error(SILENT, { cause: problem });
      // One left over from an older key would block a new one.
      await (await pushManager.getSubscription())?.unsubscribe();
      await pause(2000);
    }
  }
}

const REFUSED = 'Alerts stay off, because the browser was told not to allow them.';
const SILENT =
  "This browser's alert service isn't answering, so alerts aren't on yet. Restart the browser and try again, or turn them on from your phone.";

export async function turnOn(key: string): Promise<void> {
  if ((await Notification.requestPermission()) !== 'granted') throw new Error(REFUSED);
  const registration = await navigator.serviceWorker.getRegistration();
  if (!registration) throw new Error("The app hasn't finished loading here. Reload the page and try again.");
  const subscription = await subscribe(registration, key);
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
