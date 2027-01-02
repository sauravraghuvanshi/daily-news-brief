/** The quieter screens: outages, past days, liked stories, interests, voices and about. */

import { liked, samples, TODAY } from './fixtures.ts';
import { day, expect, sent, story, test, view } from './helpers.ts';

test('outages lists every service, worst first, and never ticks one it could not check', async ({ page, open }) => {
  const world = await open('/status');
  const rows = page.locator('.service');
  await expect(rows).toHaveCount(7);
  await expect(rows.nth(0)).toContainText('Example Git');
  await expect(rows.nth(0)).toContainText('Major problem');
  await expect(rows.nth(0)).toContainText('Since 7:20 am, in Europe and India');
  await expect(rows.nth(0)).toContainText('Not working: Builds, Deployments.');
  await expect(rows.nth(0).getByRole('link', { name: /Builds are not starting/ })).toHaveAttribute('target', '_blank');
  await expect(rows.nth(1)).toContainText('Smaller problem');
  await expect(rows.nth(1)).toContainText("Example Cloud's public page covers widespread incidents only.");
  await expect(rows.nth(2)).toContainText('Example Models');
  await expect(rows.nth(2)).toContainText('Not checked since 2:40 am');
  await expect(rows.nth(2)).not.toContainText('Working');
  await expect(rows.nth(2).locator('.level-none')).toHaveCount(0);
  await expect(page.getByText('People are reporting problems.')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Fixed in the last two weeks' })).toContainText(
    '5 January, 2:10 pm to 5:20 pm',
  );

  const looks = () => sent(world, 'GET', '/api/status').length;
  const before = looks();
  await page.clock.runFor(61_000);
  await expect.poll(looks).toBeGreaterThan(before);
});

test('past days shows every day but today, ten to a page', async ({ page, open }) => {
  await open('/');
  await view(page, 'Past days').click();
  const list = page.locator('.editions > li');
  await expect(list).toHaveCount(10);
  await expect(list.first()).toContainText('Tuesday 5 January');
  await expect(view(page, 'Past days')).toHaveAttribute('aria-current', 'page');
  await expect(page.getByText('Page 1 of 3')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Previous page' })).toHaveCount(0);
  await page.getByRole('link', { name: 'Next page' }).click();
  await expect(page.getByText('Page 2 of 3')).toBeVisible();
  // A page that's already loaded starts at its first day too, not where the button was.
  await page.getByRole('link', { name: 'Previous page' }).click();
  await expect(page.getByText('Page 1 of 3')).toBeVisible();
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(0);
  await page.getByRole('link', { name: 'Next page' }).click();
  await page.getByRole('link', { name: 'Next page' }).click();
  await expect(page.getByText('Page 3 of 3')).toBeVisible();
  await expect(list).toHaveCount(2);
  await expect(page.getByRole('link', { name: 'Next page' })).toHaveCount(0);
});

test('a past day is clearly dated, and plays', async ({ page, open }) => {
  await open('/?past=1');
  await page.getByRole('link', { name: /^Tuesday 5 January/ }).click();
  await expect(day(page)).toHaveText('Tuesday 5 January');
  await expect(page).toHaveTitle('Tuesday 5 January - Daily News Brief');
  await expect(view(page, 'Past days')).toHaveAttribute('aria-current', 'true');
  await expect(view(page, 'Today')).not.toHaveAttribute('aria-current');
  await expect(page.getByText("You're done for today.")).toHaveCount(0);
  await expect(page.getByRole('slider', { name: 'Place in the episode' })).toBeVisible();
});

test('search finds stories and opens them where they are', async ({ page, open }) => {
  await open('/?past=1');
  await page.getByRole('searchbox', { name: 'Search every story' }).fill('star map');
  await page.getByRole('button', { name: 'Search' }).click();
  await expect(page.getByText('One story for “star map”.')).toBeVisible();
  await page.getByRole('link', { name: /^A 400-year-old star map/ }).click();
  await expect(story(page, 8)).toBeInViewport();

  await page.goto('/?q=zebra');
  await expect(page.getByText('No story mentions “zebra”.')).toBeVisible();
  await page.getByRole('link', { name: 'Show all past days' }).click();
  await expect(page.locator('.editions > li')).toHaveCount(10);
});

test('a liked story is kept whole, in a list of its own', async ({ page, open }) => {
  const world = await open('/?liked=1');
  await expect(page.getByText('Nothing yet. Tap Like under a story, and it stays here for good.')).toBeVisible();

  world.today = { ...world.today, votes: liked(2, 3) };
  await page.reload();
  await expect(page.getByText('2 stories, kept for good.')).toBeVisible();
  const first = page.getByRole('article', { name: /^Example Cloud ends free outbound data/ });
  await expect(first).toContainText('Wednesday 6 January. Cloud services');
  await expect(first).toContainText('Why it matters');
  await expect(first.getByRole('list', { name: 'Sources' }).getByRole('link')).toHaveCount(2);

  // Its day is one tap away, for as long as that's kept. The story stays either way.
  const last = page.getByRole('article', { name: /^Example Git couldn't run builds/ });
  await expect(last.getByRole('link', { name: /^That day/ })).toHaveCount(0);
  await first.getByRole('button', { name: /^Liked, Example Cloud ends/ }).click();
  await expect(first.getByRole('button', { name: /^Like, Example Cloud ends/ })).toBeVisible();
  await expect.poll(() => sent(world, 'DELETE', `/api/votes/${TODAY}-02`)).toHaveLength(1);
  await first.getByRole('link', { name: /^That day, Wednesday 6 January/ }).click();
  await expect(page).toHaveURL(`/archive/${TODAY}#${TODAY}-02`);
  await expect(story(page, 2)).toBeInViewport();
});

test('a story liked a moment ago is in the list at once', async ({ page, open }) => {
  await open('/?liked=1');
  await expect(page.getByText('Nothing yet.')).toBeVisible();
  await view(page, 'Today').click();
  await story(page, 2).getByRole('button', { name: 'Like, story 2', exact: true }).click();
  await expect(story(page, 2).getByRole('button', { name: 'Liked, story 2', exact: true })).toBeVisible();
  await view(page, 'Liked stories').click();
  await expect(page.getByText('One story, kept for good.')).toBeVisible({ timeout: 4000 });
});

test('old links to the archive still lead to what they showed', async ({ page, open }) => {
  await open('/archive');
  await expect(page).toHaveURL('/?past=1');
  await expect(page.locator('.editions > li')).toHaveCount(10);
  for (const [old, now] of [
    ['/archive?page=2', '/?page=2&past=1'],
    ['/archive?liked=1', '/?liked=1'],
    ['/archive?q=star%20map', '/?q=star+map'],
    ['/archive?reads=1', '/reads?past=1'],
  ] as const) {
    await page.goto(old);
    await expect(page).toHaveURL(now);
  }
});

test('a weekly review says what changed and what to watch', async ({ page, open }) => {
  await open('/archive/2027-01-02-weekly');
  await expect(day(page)).toHaveText('Weekly review Saturday 2 January');
  await expect(story(page, 1)).toContainText('What changed Two more outlets have confirmed it');
  await expect(story(page, 1)).toContainText('What to watch The company says it will answer questions');
});

test('interests says what was learned, and lets the reader pause or delete it', async ({ page, open }) => {
  const world = await open('/taste');
  const learned = page.getByRole('region', { name: "What we've learned" });
  await expect(learned.getByText('You like Cloud services (5 likes).')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Still learning' })).toContainText('Needs 1 more vote.');

  await learned.getByRole('button', { name: /^Pause: You like Cloud services/ }).click();
  await expect(learned.getByRole('button', { name: /^Resume: You like Cloud services/ })).toBeVisible();
  await learned.getByRole('button', { name: /^Delete: You want less of funding/ }).click();
  await expect(learned.getByText('You want less of funding stories')).toHaveCount(0);
  expect(sent(world, 'PATCH', '/api/taste')).toEqual([
    { key: 'topic|cloud', action: 'pause' },
    { key: 'kind|funding', action: 'delete' },
  ]);
});

test('a suggestion changes nothing until the reader says yes', async ({ page, open }) => {
  const world = await open('/taste');
  await page.getByRole('region', { name: 'A suggestion' }).getByRole('button', { name: 'Yes' }).click();
  await expect(page.getByRole('region', { name: 'A suggestion' })).toHaveCount(0);
  expect(sent(world, 'POST', '/api/suggestions/s1')).toEqual([{ accept: true }]);
});

test('topics can be edited, added and moved, and are saved with the whole profile', async ({ page, open }) => {
  const world = await open('/taste');
  const topics = page.getByRole('region', { name: 'Topics' });
  await topics.getByRole('button', { name: 'Edit Cloud services' }).click();
  await topics.getByLabel('Name', { exact: true }).fill('Cloud prices');
  await topics.getByLabel('Most').selectOption('4');
  await topics.getByLabel('Names to follow').fill('Example Cloud, Example Storage, Example Network');
  await topics.getByRole('button', { name: 'Move up' }).click();
  await topics.getByRole('button', { name: 'Done' }).click();
  await topics.getByRole('button', { name: 'Add a topic' }).click();
  await topics.getByLabel('Name', { exact: true }).fill('Space');
  await topics.getByRole('button', { name: 'Done' }).click();
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByRole('button', { name: 'Save changes' })).toHaveCount(0);

  const [saved] = sent(world, 'PUT', '/api/profile') as { version: number; topics: { id: string; name: string }[] }[];
  expect(saved?.version).toBe(1);
  expect(saved?.topics[0]).toMatchObject({
    id: 'cloud',
    name: 'Cloud prices',
    stories: [1, 4],
    follow: ['Example Cloud', 'Example Storage', 'Example Network'],
  });
  expect(saved?.topics.at(-1)).toMatchObject({ id: 'space', name: 'Space' });
});

test('a source is tested before it is added, and can be removed and brought back', async ({ page, open }) => {
  const world = await open('/taste');
  const sources = page.getByRole('region', { name: 'Sources' });
  await sources.getByLabel('Add a source by its address').fill('nothing.example');
  await sources.getByRole('button', { name: 'Test it' }).click();
  await expect(sources.getByRole('alert')).toContainText('no articles were found on it');

  await sources.getByLabel('Add a source by its address').fill('cloud-costs.example/news');
  await sources.getByRole('button', { name: 'Test it' }).click();
  await expect(sources.getByText('Outbound data, explained with one invoice')).toBeVisible();
  await sources.getByRole('button', { name: 'Add this source' }).click();
  await expect(sources.getByRole('alert')).toHaveText('Tick at least one topic first.');

  await sources.getByRole('button', { name: 'Topics None yet' }).click();
  await sources.getByRole('checkbox', { name: 'Developer tools' }).check();
  await sources.getByRole('checkbox', { name: 'Cloud services' }).check();
  await page.keyboard.press('Escape');
  const picker = sources.getByRole('button', { name: 'Topics Cloud services, Developer tools' });
  await expect(picker).toBeFocused();
  await expect(picker).toHaveAttribute('aria-expanded', 'false');
  await sources.getByRole('button', { name: 'Add this source' }).click();
  await expect
    .poll(() => sent(world, 'POST', '/api/sources'))
    .toEqual([{ url: 'https://cloud-costs.example/news', topics: ['cloud', 'agents'] }]);
  await sources.getByRole('button', { name: /^Cloud services 3 sources/ }).click();
  await sources.getByRole('button', { name: /^Developer tools 2 sources/ }).click();
  await expect(sources.getByRole('link', { name: /^cloud-costs\.example/ })).toHaveCount(2);

  await sources.getByRole('button', { name: /^AI models and labs 3 sources, 1 not answering/ }).click();
  await expect(sources.getByText('Not answering for 4 days: the site answered 429.')).toBeVisible();
  await sources.getByRole('button', { name: 'Remove Example Review' }).click();
  await expect(sources.getByRole('button', { name: 'Bring back Example Review' })).toBeVisible();
});

test('voices can be compared and chosen', async ({ page, open }) => {
  const world = await open('/voices');
  await expect(page.getByText('In use now')).toHaveCount(1);
  await page.getByRole('button', { name: 'Play American, MAI-Voice' }).click();
  await expect(page.getByRole('button', { name: 'Pause American, MAI-Voice' })).toBeVisible();
  await page.getByRole('button', { name: 'Play Indian, MAI-Voice' }).click();
  await expect(page.getByRole('button', { name: 'Play American, MAI-Voice' })).toBeVisible();
  await page.getByRole('button', { name: 'Use these voices: Indian, MAI-Voice' }).click();
  await expect
    .poll(() => (sent(world, 'PUT', '/api/profile')[0] as { voices: unknown } | undefined)?.voices)
    .toEqual({ pair: 'mai-in' });

  await page
    .getByLabel('An MP3 file, up to 25 MB')
    .setInputFiles({ name: 'mine.mp3', mimeType: 'audio/mpeg', buffer: Buffer.from('ID3 made up') });
  await page.getByRole('button', { name: 'Add it' }).click();
  await expect(page.getByRole('heading', { name: 'Your own sample', exact: true })).toBeVisible();
});

test('the first samples can be recorded from the page', async ({ page, open }) => {
  const world = await open('/voices', {
    answers: { 'GET /api/voices/samples': () => ({ json: { ...samples(), items: [], missing: 3 } }) },
  });
  await page.getByRole('button', { name: 'Record the samples' }).click();
  await expect(page.getByRole('heading', { name: 'American, Azure HD' })).toBeVisible();
  expect(sent(world, 'POST', '/api/voices/samples')).toEqual([{}]);
});

test('voices added later can be recorded next to the ones that are there', async ({ page, open }) => {
  const some = { ...samples(), items: samples().items.slice(0, 2), missing: 1 };
  await open('/voices', { answers: { 'GET /api/voices/samples': () => ({ json: some }) } });
  await expect(page.getByText('One more pair has no sample yet.')).toBeVisible();
  await page.getByRole('button', { name: 'Record the missing samples' }).click();
  await expect(page.getByRole('heading', { name: 'Indian, MAI-Voice' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Record the missing samples' })).toHaveCount(0);
});

test('about says what was missed, what failed, what it cost and what happens to the data', async ({ page, open }) => {
  await open('/about');
  await expect(page.getByText('40 big stories this week. We carried 38.')).toBeVisible();
  await expect(page.getByText('None of our sources had it.')).toBeVisible();
  await expect(page.getByText("2 of 106 didn't answer last time.")).toBeVisible();
  await expect(page.getByText('Example Wire covers the same topic and is working.')).toBeVisible();
  await expect(page.getByText('US$17.37 so far this month.')).toBeVisible();
  await expect(page.getByRole('row', { name: /^Microsoft Defender for Cloud.* US\$6\.08$/ })).toBeVisible();
  await expect(page.getByRole('row', { name: 'Writing and checking 1 min 45 sec' })).toBeVisible();
  await expect(page.getByRole('row', { name: 'Left for talk, questions and podcasts of reads this month US$7.20' })).toBeVisible();
  await expect(page.getByText('Example Motors plans a smaller battery')).toBeVisible();
  await expect(page.getByText('example-writer-2 stops on 20 February.')).toBeVisible();
  await expect(page.getByText('no audio, transcript or question is stored')).toBeVisible();
  await expect(page.getByText('Commit a1b2c3d, built on 4 January.')).toBeVisible();
});
