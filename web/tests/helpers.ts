import { expect, test as base, type Page } from '@playwright/test';
import { fake, type World } from './fake.ts';
import { NOW } from './fixtures.ts';

interface Fixtures {
  /** Opens a screen at 8:05 am on Wednesday 6 January 2027, with the stand-in API behind it. */
  open: (path?: string, change?: Partial<World>) => Promise<World>;
}

export const test = base.extend<Fixtures>({
  open: async ({ page }, use) => {
    const problems: string[] = [];
    page.on('pageerror', (problem) => problems.push(problem.message));
    page.on('console', (message) => {
      if (message.type() === 'error' && /Content Security Policy|React/.test(message.text()))
        problems.push(message.text());
    });
    await page.clock.install({ time: new Date(NOW) });
    await use(async (path = '/', change) => {
      const world = await fake(page, change);
      await page.goto(path);
      return world;
    });
    expect(problems, 'errors on the page').toEqual([]);
  },
});

export { expect };

/** What the one audio element is doing. */
export const sound = (page: Page) =>
  page.locator('#root > audio').evaluate((audio: HTMLAudioElement) => ({
    time: audio.currentTime,
    paused: audio.paused,
    rate: audio.playbackRate,
    source: audio.src,
  }));

/** The heading that says which day an edition is from. */
export const day = (page: Page) => page.locator('.day').getByRole('heading');

/** One of the ways around a section, such as Past days. */
export const view = (page: Page, name: string) =>
  page.getByRole('navigation', { name: 'What to show' }).getByRole('link', { name });

export const slider = (page: Page) => page.getByRole('slider', { name: 'Place in the episode' });

export const story = (page: Page, number: number) =>
  page.getByRole('article', { name: new RegExp(`^Story ${number}: `) });

/** The bodies sent to one address so far. */
export const sent = (world: World, method: string, path: string) =>
  world.calls.filter((call) => call.method === method && call.path === path).map((call) => call.body);
