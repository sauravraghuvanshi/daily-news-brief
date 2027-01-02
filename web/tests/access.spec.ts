/** Checks every screen and main state with axe, in light and dark. */

import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import type { World } from './fake.ts';
import { catchUp, edition, liked, me, today, TODAY } from './fixtures.ts';
import { expect, story, test } from './helpers.ts';
import { pretendToTalk, tell } from './talk-fake.ts';

interface Screen {
  name: string;
  path: string;
  world?: () => Partial<World>;
  before?: (page: Page) => Promise<void>;
  /** Opens the parts that start closed. */
  act?: (page: Page) => Promise<void>;
}

const yesterday = () => edition({ id: '2027-01-05' });
const building = { id: TODAY, status: 'running' as const, now: 'Writing and checking 10 stories', done: 3 };

const screens: Screen[] = [
  {
    name: 'today, with everything open',
    path: '/',
    world: () => ({ today: today({ catch_up: catchUp }) }),
    act: async (page) => {
      await page.getByRole('button', { name: 'Transcript' }).click();
      await page.getByRole('button', { name: /^Story 2:/ }).click();
      await story(page, 1)
        .getByRole('button', { name: /^Confirmed/ })
        .click();
      await story(page, 1).getByRole('button', { name: 'Why am I seeing this?' }).click();
      await story(page, 1).getByRole('button', { name: 'Dislike, story 1', exact: true }).click();
      await story(page, 3).getByRole('button', { name: 'Like, story 3', exact: true }).click();
      await expect(page.locator('.dock')).toBeVisible();
    },
  },
  {
    name: 'today, being made',
    path: '/',
    world: () => ({ today: today({ state: 'building', edition: yesterday(), building }) }),
  },
  { name: 'today, failed', path: '/', world: () => ({ today: today({ state: 'failed', edition: yesterday() }) }) },
  {
    name: 'today, before the first brief',
    path: '/',
    world: () => ({ today: today({ state: 'none', edition: null }) }),
  },
  {
    name: 'signed out',
    path: '/',
    world: () => ({ answers: { 'GET /api/me': () => ({ status: 401, json: { message: 'No' } }) } }),
  },
  { name: 'outages', path: '/status' },
  {
    name: 'ask, with an answer',
    path: '/ask?q=How%20much%20does%20it%20cost%3F',
    act: async (page) => {
      await page.getByRole('main').getByRole('button', { name: 'Ask', exact: true }).click();
      await expect(page.getByRole('article')).toBeVisible();
    },
  },
  {
    name: 'talk',
    path: '/ask',
    before: pretendToTalk,
    act: async (page) => {
      await page.getByRole('button', { name: 'Talk instead' }).click();
      await expect(page.getByRole('heading', { name: 'The microphone is on' })).toBeVisible();
      await tell(
        page,
        { type: 'session.input_transcript.delta', delta: 'Hello' },
        { type: 'session.output_transcript.delta', delta: 'Good morning.' },
      );
    },
  },
  { name: 'past days', path: '/?past=1' },
  { name: 'one past day', path: '/archive/2027-01-02-weekly' },
  { name: 'more', path: '/more' },
  {
    name: 'interests, with a topic and a source open',
    path: '/taste',
    act: async (page) => {
      await page.getByRole('button', { name: /^AI models and labs 3 sources/ }).click();
      await page.getByRole('button', { name: 'Edit Cloud services' }).click();
      await page.getByLabel('Name', { exact: true }).fill('Cloud prices');
      await page.getByRole('button', { name: 'Topics None yet' }).click();
    },
  },
  {
    name: 'liked stories',
    path: '/?liked=1',
    world: () => ({ today: today({ votes: liked(2, 3) }) }),
  },
  { name: 'weekly reads, past weeks', path: '/reads?past=1' },
  {
    name: 'weekly reads, with everything open',
    path: '/reads',
    act: async (page) => {
      const card = page.getByRole('article', { name: 'The case for smaller models' });
      await card.getByRole('button', { name: 'Key points' }).click();
      await card.getByRole('button', { name: 'Transcript' }).click();
      await card.getByRole('button', { name: /^Listen/ }).click();
      await expect(page.locator('.dock')).toBeVisible();
      await page
        .getByRole('article', { name: 'What our worst launch taught us' })
        .getByRole('button', { name: /^Make a podcast/ })
        .click();
    },
  },
  { name: 'reads the reader liked', path: '/reads?liked=1' },
  { name: 'saved links', path: '/saved' },
  {
    name: 'settings, with the link shown',
    path: '/settings',
    act: async (page) => {
      await page.getByRole('button', { name: 'Show the link' }).click();
      await page.getByRole('button', { name: 'Create a new link' }).click();
      await page.getByLabel('Ready by').fill('06:45');
    },
  },
  { name: 'voices', path: '/voices' },
  { name: 'about', path: '/about' },
  {
    name: 'setup, the plan',
    path: '/setup?step=planning',
    world: () => ({ me: me({ set_up: false }) }),
    act: (page) => expect(page.getByRole('heading', { level: 1 })).toHaveText("Here's your plan"),
  },
  {
    name: 'setup, a question',
    path: '/setup?step=3',
    world: () => ({ me: me({ set_up: false }) }),
  },
];

for (const colorScheme of ['light', 'dark'] as const) {
  for (const { name, path, world, before, act } of screens) {
    test(`${name}, in ${colorScheme}`, async ({ page, open }) => {
      await page.emulateMedia({ colorScheme, reducedMotion: 'reduce' });
      await before?.(page);
      await open(path, world?.());
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      await expect(page.locator('.loading')).toHaveCount(0);
      await act?.(page);
      const { violations } = await new AxeBuilder({ page }).analyze();
      const serious = violations
        .filter(({ impact }) => impact === 'serious' || impact === 'critical')
        .map(
          ({ id, help, nodes }) =>
            `${id}: ${help}\n  ${nodes
              .slice(0, 4)
              .map((node) => `${node.target.join(' ')} ${node.any[0]?.message ?? ''}`)
              .join('\n  ')}`,
        );
      expect(serious).toEqual([]);
    });
  }
}

test('nothing is wider than a small phone, even with text at twice the size', async ({ page, open }, info) => {
  test.skip(info.project.name !== 'phone', 'It sets its own width.');
  await page.addInitScript(() => {
    addEventListener('DOMContentLoaded', () => (document.documentElement.style.fontSize = '200%'));
  });
  await open('/', { today: today({ votes: liked(2, 3) }) });
  const paths = ['/', '/?past=1', '/?liked=1', '/status', '/ask', '/reads', '/reads?past=1', '/taste', '/saved', '/settings', '/voices', '/about'];
  for (const path of paths) {
    await page.goto(path);
    await expect(page.locator('.loading')).toHaveCount(0);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(over, path).toBeLessThanOrEqual(0);
  }
});

test('what a finger touches is at least 44 pixels tall', async ({ page, open }, info) => {
  test.skip(info.project.name !== 'phone', 'Only phones are touched.');
  await open('/', { today: today({ votes: liked(2, 3) }) });
  const paths = ['/', '/?past=1', '/?liked=1', '/status', '/ask', '/reads', '/reads?past=1', '/more', '/taste', '/saved', '/settings', '/voices'];
  for (const path of paths) {
    await page.goto(path);
    await expect(page.locator('.loading')).toHaveCount(0);
    const small = await page.evaluate(() =>
      [
        ...document.querySelectorAll<HTMLElement>(
          'button, select, input, textarea, .nav a, .views a, .minute a, .sources a, .editions a, .more a, .act, .older a, .button',
        ),
      ]
        .filter((element) => element.offsetParent && !element.closest('.tick, .days, p'))
        .filter((element) => element.getBoundingClientRect().height < 43.5)
        .map((element) => `${element.tagName} ${element.className} ${element.textContent?.slice(0, 30)}`),
    );
    expect(small, path).toEqual([]);
  }
});

test('the names in the bottom bar fit a small phone, each on one line', async ({ page, open }, info) => {
  test.skip(info.project.name !== 'phone', 'Laptops have a list at the side.');
  await page.setViewportSize({ width: 320, height: 640 });
  await open('/');
  const links = page.getByRole('navigation', { name: 'Main' }).getByRole('link').filter({ visible: true });
  await expect(links).toHaveText(['Daily brief', 'Weekly reads', 'Outages', 'Ask', 'More']);
  const tight = await links.evaluateAll((all) =>
    all
      .map((link) => {
        const words = document.createRange();
        words.selectNodeContents(link.lastChild ?? link);
        const [line, another] = words.getClientRects();
        const box = link.getBoundingClientRect();
        return !line || another || line.left < box.left || line.right > box.right ? link.textContent : '';
      })
      .filter(Boolean),
  );
  expect(tight).toEqual([]);
});
