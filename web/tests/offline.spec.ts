/** The app without a connection, and the service worker behind it. */

import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { fake, type World } from './fake.ts';
import { edition, NOW, today, TODAY } from './fixtures.ts';
import { sent, sound, story } from './helpers.ts';

test.use({ serviceWorkers: 'allow' });
test.slow(); // Each test starts with an empty browser that has to install the service worker first.

const episode = `/api/editions/${TODAY}/audio.mp3`;

/** Opens the app once with a connection, and waits until everything it needs is saved. */
async function openOnce(page: Page, context: BrowserContext): Promise<World> {
  const world = await fake(context);
  await page.clock.install({ time: new Date(NOW) });
  await page.goto('/');
  await expect(page.getByRole('article')).toHaveCount(8);
  const inControl = () => page.evaluate(() => navigator.serviceWorker.controller !== null);
  await expect.poll(inControl, { timeout: 60_000 }).toBe(true);
  await page.clock.runFor(4500);
  await expect.poll(() => saved(page)).toEqual(expect.arrayContaining(['/', '/api/me', '/api/today', episode]));
  return world;
}

/** Every address kept on this device. */
const saved = (page: Page) =>
  page.evaluate(async () => {
    const found = [];
    for (const name of await caches.keys()) {
      for (const request of await (await caches.open(name)).keys()) found.push(new URL(request.url).pathname);
    }
    return found;
  });

async function disconnect(context: BrowserContext, world: World, off: boolean): Promise<void> {
  world.offline = off;
  await context.setOffline(off);
}

test('without a connection, reading and playing still work', async ({ page, context }) => {
  const world = await openOnce(page, context);
  await disconnect(context, world, true);
  await page.reload();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Wednesday 6 January');
  await expect(page.getByText(/^Offline\. Today's brief still works/)).toBeVisible();
  await expect(page.getByRole('article')).toHaveCount(8);

  await page.getByRole('button', { name: /^Story 7:/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(202);

  const part = (range: string) =>
    page.evaluate(
      async ([address, asked]) => {
        const reply = await fetch(address, { headers: { Range: asked } });
        return [reply.status, reply.headers.get('Content-Range'), (await reply.arrayBuffer()).byteLength];
      },
      [episode, range] as const,
    );
  const size = 44 + 307 * 4000;
  expect(await part('bytes=100-199')).toEqual([206, `bytes 100-199/${size}`, 100]);
  expect(await part('bytes=-50')).toEqual([206, `bytes ${size - 50}-${size - 1}/${size}`, 50]);
  expect(await part(`bytes=${size}-`)).toEqual([416, `bytes */${size}`, 0]);
});

test('a vote made without a connection waits, and is sent later', async ({ page, context }) => {
  const world = await openOnce(page, context);
  await disconnect(context, world, true);
  await story(page, 2).getByRole('button', { name: 'Like, story 2', exact: true }).click();
  await expect(page.getByText("One change will be sent when you're back.")).toBeVisible();
  await page.reload();
  await expect(story(page, 2).getByRole('button', { name: 'Liked, story 2' })).toBeVisible();
  expect(sent(world, 'POST', '/api/votes')).toEqual([]);

  await disconnect(context, world, false);
  await expect
    .poll(() => sent(world, 'POST', '/api/votes'))
    .toEqual([{ story: `${TODAY}-02`, vote: 'like', reason: '', source: 'app' }]);
  await expect(page.getByText(/^Offline\./)).toHaveCount(0);
});

test('a connection that hangs opens the saved app after three seconds', async ({ page, context }) => {
  await openOnce(page, context);
  await context.route('http://localhost:4173/', () => new Promise(() => undefined));
  const start = Date.now();
  await page.goto('/');
  await expect(page.getByRole('article')).toHaveCount(8);
  expect(Date.now() - start).toBeGreaterThan(2900);
});

test('a copy saved yesterday is never taken for today, and gives way once there is a connection', async ({
  page,
  context,
}) => {
  const world = await openOnce(page, context);
  await disconnect(context, world, true);
  const later = await context.newPage();
  await later.clock.install({ time: new Date('2027-01-07T02:35:00Z') });
  await later.goto('/');
  await expect(later.getByRole('heading', { level: 1 })).toHaveText('The last edition Wednesday 6 January');
  await expect(later.getByText("Today's brief needs a connection.")).toBeVisible();
  await expect(later.getByText("There's no brief today.")).toHaveCount(0);

  world.today = today({ edition: edition({ id: '2027-01-07' }) });
  await disconnect(context, world, false);
  await expect(later.getByRole('heading', { level: 1 })).toHaveText('Thursday 7 January');
});

test('someone who loses access keeps no copy', async ({ page, context }) => {
  const world = await openOnce(page, context);
  const message = 'This brief belongs to someone else. Ask its owner to add you.';
  world.answers['GET /api/me'] = () => ({ status: 403, json: { message } });
  await page.reload();
  await expect(page.getByText(message)).toBeVisible();
  await expect.poll(async () => (await saved(page)).filter((path) => path.startsWith('/api/'))).toEqual([]);
});

test('nothing private is kept beyond the brief itself', async ({ page, context }) => {
  await openOnce(page, context);
  await page.getByRole('link', { name: 'Archive' }).first().click();
  await page.goto('/settings');
  await expect(page.getByRole('heading', { name: 'When it arrives' })).toBeVisible();
  const kept = (await saved(page)).filter(
    (path) => path.startsWith('/api/') || path.startsWith('/.auth') || path.startsWith('/podcast'),
  );
  expect(kept.sort()).toEqual([episode, '/api/me', '/api/today']);
});

test('a redirect to the sign-in page is followed, and never kept as the app', async ({ page, context }) => {
  await openOnce(page, context);
  await context.route('http://localhost:4173/', (route) =>
    route.fulfill({ status: 302, headers: { Location: '/.auth/login/aad' } }),
  );
  await context.route('**/.auth/**', (route) =>
    route.fulfill({ contentType: 'text/html', body: '<h1>Sign in here</h1>' }),
  );
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Sign in here' })).toBeVisible();
  const shell = await page.evaluate(async () => (await caches.match('/'))?.text());
  expect(shell).toContain('<div id="root">');
  expect((await saved(page)).filter((path) => path.includes('.auth'))).toEqual([]);
});

test('an alert says what happened, and opens its screen in the window that is already there', async ({
  page,
  context,
}) => {
  await openOnce(page, context);
  const [worker] = context.serviceWorkers();
  const message = {
    title: 'Example Git: builds are not starting',
    body: 'Since 7:20 am.',
    url: '/status',
    tag: 'git-1',
  };
  // Headless Chromium refuses to show alerts, so this notes what the worker asks for and then taps it.
  // The worker's own types aren't loaded here, so this part is plain script.
  const asked = await worker?.evaluate(`(() => {
    let asked;
    self.registration.showNotification = async (title, options) => {
      asked = { title, ...options };
    };
    self.dispatchEvent(new PushEvent('push', { data: ${JSON.stringify(JSON.stringify(message))} }));
    const tap = new ExtendableEvent('notificationclick');
    tap.notification = { data: asked.data, close: () => undefined };
    self.dispatchEvent(tap);
    return asked;
  })()`);
  expect(asked).toMatchObject({
    title: message.title,
    body: message.body,
    tag: message.tag,
    renotify: false,
    icon: '/icons/icon-192.png',
    badge: '/icons/badge-96.png',
  });
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Is anything down?');
});
