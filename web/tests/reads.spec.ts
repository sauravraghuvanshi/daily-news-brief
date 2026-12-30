/** Weekly reads: a place apart from the brief, likes that last, and podcasts only when asked for. */

import type { Page } from '@playwright/test';
import { LISTS, me, reads, TODAY } from './fixtures.ts';
import { expect, sent, sound, test } from './helpers.ts';

const FIRST = '2027-01-02-00000001';
const WITH_PODCAST = '2027-01-02-00000002';
const card = (page: Page, title: string) => page.getByRole('article', { name: title });

test('shows the list in its groups, each read with its author, source and a way to the original', async ({
  page,
  open,
}) => {
  await open('/reads');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Weekly reads');
  await expect(page.getByRole('heading', { level: 2 })).toHaveText([
    'People running tech and AI',
    'Engineering and startups',
    'Outlooks and predictions',
    'Banks and markets',
    'Other lists',
  ]);
  await expect(page.getByText('Saturday 2 January. 5 reads.')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Outlooks and predictions' })).toContainText(
    'Forecasts are often wrong.',
  );
  const first = card(page, 'What our worst launch taught us');
  await expect(first).toContainText('Meera Rao, CTO of Example Cloud');
  await expect(first).toContainText('Example Cloud, 29 December 2026. 6 min read.');
  await expect(first).toContainText('Why read it Use her checklist');
  const away = first.getByRole('link', { name: /^Read it, What our worst launch/ });
  await expect(away).toHaveAttribute('href', `https://example-cloud.example/${FIRST}`);
  await expect(away).toHaveAttribute('rel', 'noopener noreferrer');
  // Some publishers give only a month.
  await expect(card(page, 'Credit after the rate rises')).toContainText('Example Bank, December 2026');
});

test('each group is one tap away', async ({ page, open }) => {
  await open('/reads');
  await page.getByRole('navigation', { name: 'Go to' }).getByRole('link', { name: 'Outlooks' }).click();
  const heading = page.getByRole('heading', { name: 'Outlooks and predictions' });
  await expect(heading).toBeFocused();
  await expect(heading).toBeInViewport();
});

test('a like is sent at once, and the read is then in its own list', async ({ page, open }) => {
  const world = await open('/reads');
  await card(page, 'What our worst launch taught us')
    .getByRole('button', { name: /^Like,/ })
    .click();
  await expect(card(page, 'What our worst launch taught us').getByRole('button', { name: /^Liked,/ })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  expect(sent(world, 'POST', `/api/reads/${FIRST}/like`)).toHaveLength(1);

  await page.getByRole('link', { name: 'Reads you liked' }).click();
  await expect(page.getByRole('article')).toHaveCount(2);
  await expect(page.getByText('2 reads, kept for good')).toBeVisible();
  await card(page, 'What our worst launch taught us')
    .getByRole('button', { name: /^Liked,/ })
    .click();
  await expect.poll(() => sent(world, 'DELETE', `/api/reads/${FIRST}/like`).length).toBe(1);
});

test('a podcast is made only when asked for, and plays when it is ready', async ({ page, open }) => {
  const world = await open('/reads');
  const first = card(page, 'What our worst launch taught us');
  await expect(first.getByRole('button', { name: /^Listen/ })).toHaveCount(0);
  expect(world.calls.filter((call) => call.path.endsWith('/podcast'))).toHaveLength(0);

  await first.getByRole('button', { name: /^Make a podcast/ }).click();
  await expect(first).toContainText('Writing the script. It takes about four minutes');
  await expect(first.getByRole('button', { name: /^Making it/ })).toBeDisabled();
  expect(sent(world, 'POST', `/api/reads/${FIRST}/podcast`)).toHaveLength(1);

  await page.clock.runFor(5000);
  await first.getByRole('button', { name: /^Listen 5 min/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(0.2);
  expect((await sound(page)).source).toContain(`/api/reads/${FIRST}/audio.mp3`);
  await expect(first.getByRole('button', { name: /^Pause/ })).toBeVisible();
});

test('the small player names the read, and leads back to it', async ({ page, open }) => {
  const world = await open('/reads');
  await card(page, 'The case for smaller models')
    .getByRole('button', { name: /^Listen/ })
    .click();
  const dock = page.locator('.dock');
  await expect(dock).toContainText('The case for smaller models');
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(0.2);
  expect(await page.evaluate(() => navigator.mediaSession.metadata?.title)).toBe('The case for smaller models');

  // The brief doesn't take over, and a read never counts as an edition that was opened.
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Today' }).click();
  await expect(page.locator('.player')).toBeVisible();
  expect((await sound(page)).paused).toBe(false);
  expect(world.calls.filter((call) => call.path.includes(`/api/editions/${WITH_PODCAST}`))).toHaveLength(0);
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
  await dock.getByRole('link').click();
  await expect(page).toHaveURL(new RegExp(`/reads\\?week=2027-01-02#${WITH_PODCAST}$`));
  await expect(card(page, 'The case for smaller models')).toBeInViewport();
});

test('the transcript follows the sound and moves it', async ({ page, open }) => {
  await open('/reads');
  const read = card(page, 'The case for smaller models');
  await read.getByRole('button', { name: 'Transcript' }).click();
  await read.getByRole('button', { name: /That the queue mattered more/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThanOrEqual(40);
  await expect(read.locator('.transcript [aria-current]')).toContainText('That the queue mattered more');
});

test('says why a podcast failed, and why one is refused', async ({ page, open }) => {
  const refusal = 'New podcasts of reads are off until tomorrow, to keep within today’s spending limit.';
  await open('/reads', {
    answers: { [`POST /api/reads/${FIRST}/podcast`]: () => ({ status: 429, json: { message: refusal } }) },
  });
  await expect(card(page, 'How we cut a nine-hour job to one')).toContainText("didn't come out right this time");
  const first = card(page, 'What our worst launch taught us');
  await first.getByRole('button', { name: /^Make a podcast/ }).click();
  await expect(first.getByRole('alert')).toHaveText(refusal);
});

test('older lists are one tap away', async ({ page, open }) => {
  await open('/reads');
  await page.getByRole('link', { name: 'Saturday 26 December 2026' }).click();
  await expect(page).toHaveURL(new RegExp(`week=${LISTS[1]}$`));
  await expect(page.getByText('Saturday 26 December 2026. One read.')).toBeVisible();
});

test('before the first list, its owner can ask for one now', async ({ page, open }) => {
  let finding = '';
  const world = await open('/reads', {
    answers: {
      'GET /api/reads': () => ({ json: reads({ week: '', weeks: [], reads: [], total: 0, finding }) }),
      'POST /api/reads/find': () => {
        finding = 'Looking through the blogs';
        return { json: { ok: true } };
      },
    },
  });
  await expect(page.getByText('The first list comes on Saturday.')).toBeVisible();
  await page.getByRole('button', { name: 'Get the first list now' }).click();
  await expect(page.getByText('Looking through the blogs')).toBeVisible();
  expect(sent(world, 'POST', '/api/reads/find')).toHaveLength(1);
});

test('someone the brief is shared with can read and listen, but not like or make', async ({ page, open }) => {
  await open('/reads', { me: me({ owner: false }) });
  await expect(card(page, 'The case for smaller models').getByRole('button', { name: /^Listen/ })).toBeVisible();
  await expect(page.getByRole('button', { name: /^(Like|Liked|Make a podcast)/ })).toHaveCount(0);
});

test('Talk is about the brief, even while a read is playing', async ({ page, open }) => {
  const world = await open('/');
  await page.goto('/reads');
  await card(page, 'The case for smaller models')
    .getByRole('button', { name: /^Listen/ })
    .click();
  expect(world.today.edition?.id).toBe(TODAY);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Ask' }).click();
  await expect(page.locator('.dock')).toContainText('The case for smaller models');
});
