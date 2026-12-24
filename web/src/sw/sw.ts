/**
 * The service worker. It opens the app without a connection, plays saved episodes and shows alerts.
 * The build fills in the version and the list of files. Nothing private is kept except the last
 * brief and its audio, and nothing under /.auth, /api/settings or /podcast is ever kept.
 */

import { answerRange } from './ranges.ts';

declare const self: ServiceWorkerGlobalScope;
declare const __FILES__: string[];
declare const __VERSION__: string;

const SHELL = `shell-${__VERSION__}`;
const DATA = 'data';
const AUDIO = 'audio';
const files = new Set(__FILES__);
const saveable = new Set(['/api/today', '/api/me']);
const audioPath = /^\/api\/editions\/[\w-]+\/audio\.mp3$/;
const headers = { 'X-Requested-With': 'daily-news-brief' };

/** A sign-in page or a redirect to one must never be mistaken for the app. */
const isOurs = (reply: Response): boolean => reply.ok && !reply.redirected && reply.type === 'basic';

const wait = (ms: number) => new Promise<undefined>((done) => setTimeout(() => done(undefined), ms));

// --- Installing and updating ---------------------------------------------------------------------

self.addEventListener('install', (event) => event.waitUntil(keepShell()));

async function keepShell(): Promise<void> {
  const cache = await caches.open(SHELL);
  await Promise.all(
    ['/', ...files].map(async (path) => {
      const reply = await fetch(path, { cache: path.startsWith('/assets/') ? 'default' : 'reload' });
      if (!isOurs(reply)) throw new Error(`${path} didn't load`);
      await cache.put(path, reply);
    }),
  );
}

self.addEventListener('activate', (event) => event.waitUntil(takeOver()));

async function takeOver(): Promise<void> {
  const old = (await caches.keys()).filter((name) => name.startsWith('shell-') && name !== SHELL);
  await Promise.all(old.map((name) => caches.delete(name)));
  await self.clients.claim();
  // The page asked for these before this worker was listening, so ask once more and keep them.
  const asked = [...saveable].map((path) => new Request(path, { headers, redirect: 'manual' }));
  await Promise.allSettled(asked.map(freshOrSaved));
}

self.addEventListener('message', (event) => {
  const told = event.data as { type?: string; id?: string; version?: string };
  if (told.type === 'use-now') void self.skipWaiting();
  if (told.type === 'keep-audio' && told.id) event.waitUntil(keepAudio(told.id, told.version ?? ''));
});

// --- Answering requests --------------------------------------------------------------------------

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const { origin, pathname } = new URL(request.url);
  if (request.method !== 'GET' || origin !== self.location.origin) return;
  if (request.mode === 'navigate') {
    if (!/^\/(api|podcast|\.auth)\//.test(pathname)) event.respondWith(openPage(request));
  } else if (saveable.has(pathname)) event.respondWith(freshOrSaved(request));
  else if (audioPath.test(pathname)) event.respondWith(sound(request, pathname));
  else if (files.has(pathname)) event.respondWith(fromShell(request, pathname));
});

/** The network first. After three seconds, or if it fails, the saved app opens instead. */
async function openPage(request: Request): Promise<Response> {
  const network = fetch(request);
  const reply = await Promise.race([network.catch(() => undefined), wait(3000)]);
  // A redirect to the sign-in page has status 0 here. The browser follows it, and we keep nothing.
  if (reply && reply.status < 500) return reply;
  return (await caches.match('/', { cacheName: SHELL })) ?? network;
}

async function fromShell(request: Request, path: string): Promise<Response> {
  return (await caches.match(path, { cacheName: SHELL })) ?? fetch(request);
}

/** The network first. A saved copy says when it was saved, so the page can say so too. */
async function freshOrSaved(request: Request): Promise<Response> {
  const { pathname } = new URL(request.url);
  const cache = await caches.open(DATA);
  const saved = await cache.match(pathname);
  const network = fetch(request).then(async (reply) => {
    if (isOurs(reply)) await cache.put(pathname, await stamped(reply.clone()));
    // Someone who may no longer read this brief keeps nothing of it.
    if (reply.status === 403) await Promise.all([caches.delete(DATA), caches.delete(AUDIO)]);
    return reply;
  });
  if (!saved) return network;
  return (await Promise.race([network.catch(() => undefined), wait(6000)])) ?? saved;
}

async function stamped(reply: Response): Promise<Response> {
  const type = reply.headers.get('Content-Type') ?? 'application/json';
  return new Response(await reply.blob(), {
    headers: { 'Content-Type': type, 'X-Saved-At': new Date().toISOString() },
  });
}

// --- Audio ---------------------------------------------------------------------------------------

async function sound(request: Request, path: string): Promise<Response> {
  const kept = await caches.match(path, { cacheName: AUDIO });
  if (!kept) return fetch(request);
  const type = kept.headers.get('Content-Type') ?? 'audio/mpeg';
  return answerRange(request.headers.get('Range'), await kept.blob(), type);
}

/** Saves a whole episode, and lets go of all but the last two. */
async function keepAudio(id: string, version: string): Promise<void> {
  const path = `/api/editions/${id}/audio.mp3`;
  const cache = await caches.open(AUDIO);
  const kept = await cache.match(path);
  if (kept?.headers.get('X-Version') !== version) {
    await cache.delete(path); // An edition that was built again has new audio.
    const reply = await fetch(path, { headers, redirect: 'manual' });
    if (!isOurs(reply) || reply.status !== 200) return;
    const type = reply.headers.get('Content-Type') ?? 'audio/mpeg';
    const labels = { 'Content-Type': type, 'X-Version': version };
    await cache.put(path, new Response(await reply.blob(), { headers: labels }));
  }
  const paths = (await cache.keys()).map((one) => new URL(one.url).pathname).sort();
  await Promise.all(paths.slice(0, -2).map((old) => cache.delete(old)));
}

// --- Alerts --------------------------------------------------------------------------------------

interface Alert {
  title?: string;
  body?: string;
  url?: string;
  tag?: string;
}

self.addEventListener('push', (event) => {
  let alert: Alert = {};
  try {
    alert = event.data?.json() as Alert;
  } catch {
    // A message we can't read still has to show something, or the browser shows its own.
  }
  const details: NotificationOptions & { renotify: boolean } = {
    body: alert.body ?? 'Open the brief to see what happened.',
    tag: alert.tag ?? 'brief',
    renotify: false,
    icon: '/icons/icon-192.png',
    badge: '/icons/badge-96.png',
    data: { url: alert.url ?? '/status' },
  };
  event.waitUntil(self.registration.showNotification(alert.title ?? 'Daily News Brief', details));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const { url } = event.notification.data as { url: string };
  event.waitUntil(openAlert(new URL(url, self.location.origin)));
});

/** A provider's status page opens on its own. Our own pages open in the window that's already there. */
async function openAlert(url: URL): Promise<void> {
  if (url.origin === self.location.origin) {
    const [open] = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    if (open) {
      open.postMessage({ type: 'go', to: url.pathname + url.search + url.hash });
      await open.focus();
      return;
    }
  }
  await self.clients.openWindow(url.href);
}
