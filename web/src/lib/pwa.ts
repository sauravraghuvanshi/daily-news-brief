/** The page's side of the service worker: updates, saved audio and alerts that open a screen. */

import { player } from '../player/player.ts';
import type { Edition } from '../types.ts';
import { beforeMove, go } from './router.tsx';
import { store } from './store.ts';

/** True during a talk, so nothing reloads the page in the middle of one. */
export const talking = store(false);

let waiting: ServiceWorker | null = null;

export function startServiceWorker(): void {
  if (!import.meta.env.PROD || !('serviceWorker' in navigator)) return;
  const workers = navigator.serviceWorker;
  workers.addEventListener('message', (event) => {
    const told = event.data as { type?: string; to?: string };
    if (told.type === 'go' && told.to) go(told.to);
  });
  // A browser can refuse. The app still works, it just needs a connection.
  workers.register('/sw.js').then(
    (found?: ServiceWorkerRegistration) => found && follow(found),
    () => undefined,
  );
  beforeMove(useNewVersion);
}

function follow(registration: ServiceWorkerRegistration): void {
  const look = () => {
    waiting = registration.waiting;
  };
  look();
  registration.addEventListener('updatefound', () => {
    registration.installing?.addEventListener('statechange', look);
  });
  // An installed app can stay open for days, so ask for a new version now and then.
  setInterval(() => void registration.update().catch(() => undefined), 3_600_000);
}

/** Moves to the next screen in the new version, unless that would cut off sound. */
function useNewVersion(to: string): boolean {
  const { playing, waiting: loading } = player.get();
  if (!waiting || !navigator.serviceWorker.controller || playing || loading || talking.get()) return false;
  const move = () => location.assign(to);
  navigator.serviceWorker.addEventListener('controllerchange', move, { once: true });
  setTimeout(move, 2000);
  waiting.postMessage({ type: 'use-now' });
  waiting = null;
  return true;
}

interface Connection {
  type?: string;
  saveData?: boolean;
}

/** Asks for the whole episode once the page is quiet, so it plays without a connection. */
export function keepForLater(edition: Edition): () => void {
  const nothing = () => undefined;
  if (!edition.audio || !('serviceWorker' in navigator)) return nothing;
  const { connection } = navigator as Navigator & { connection?: Connection };
  if (connection?.saveData && connection.type !== 'wifi') return nothing;
  const wanted = { type: 'keep-audio', id: edition.id, version: edition.audio.ready_at };
  const timer = setTimeout(() => {
    void navigator.serviceWorker.ready.then((registration) => registration.active?.postMessage(wanted));
  }, 4000);
  return () => clearTimeout(timer);
}

/** Clears every saved copy on this device, after the reader deletes their data. */
export async function forgetCopies(): Promise<void> {
  if (!('caches' in window)) return;
  await Promise.all(['data', 'audio'].map((name) => caches.delete(name)));
}
