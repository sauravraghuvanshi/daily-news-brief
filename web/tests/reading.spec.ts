import { gzipSync } from 'node:zlib';
import { catchUp, edition, me, review, today, TODAY, weekly } from './fixtures.ts';
import { day, expect, slider, story, test, view } from './helpers.ts';

test('today opens in order: its name, the day, the player, what is down, one minute, the stories and an end', async ({
  page,
  open,
}) => {
  await open();
  await expect(page).toHaveTitle('Daily brief - Daily News Brief');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Daily brief');
  await expect(page.getByText('checked against its sources. Every day by 7:30 am.')).toBeVisible();
  await expect(view(page, 'Today')).toHaveAttribute('aria-current', 'page');
  await expect(page.getByText('Ready at 7:12 am. 8 stories, 5 min.')).toBeVisible();
  await expect(slider(page)).toBeVisible();
  const headings = await page.getByRole('heading', { level: 2 }).allTextContents();
  expect(headings.map((heading) => heading.trim())).toEqual([
    'Wednesday 6 January',
    'Is anything down?',
    'In one minute',
    'The stories',
    'The markets',
    'If you remember one thing',
    "You're done for today.",
    "What we couldn't check",
    'Corrections',
    'What we missed last week',
  ]);
  await expect(page.getByRole('article')).toHaveCount(8);
  await expect(page.getByText('Nothing major is down. Example Cloud has a smaller problem.')).toBeVisible();
  await expect(page.getByText('Checked at 8:01 am.')).toBeVisible();
  await expect(page.getByText('Close on Tuesday, 5 January.')).toBeVisible();
  await expect(page.getByText("We left out 1 story we couldn't confirm.")).toBeVisible();
});

test('on a day with two editions, the brief comes first and points to the weekly review, and back', async ({
  page,
  open,
}) => {
  const other = { ...review, id: TODAY, kind: 'daily' as const, stories: 8, seconds: 307 };
  await open('/', {
    today: today({ also: [review] }),
    answers: {
      [`GET /api/editions/${review.id}`]: () => ({
        json: { ...weekly(), edition: { ...weekly().edition, id: review.id, date: TODAY }, also: [other] },
      }),
    },
  });
  await expect(day(page)).toHaveText('Wednesday 6 January');
  await expect(page.getByText("There's also the weekly review, 5 min.")).toBeVisible();
  await page.getByRole('link', { name: 'the weekly review' }).click();
  await expect(page).toHaveURL(`/archive/${review.id}`);
  await expect(day(page)).toHaveText('Weekly review Wednesday 6 January');
  await expect(view(page, 'Today')).toHaveAttribute('aria-current', 'true');
  await page.getByRole('link', { name: "that day's brief" }).click();
  await expect(page).toHaveURL('/');
});

test('the markets show each close and whose view each share is, and say it is not advice', async ({ page, open }) => {
  await open();
  await page.getByRole('link', { name: 'The markets and 2 stocks to watch' }).click();
  const markets = page.getByRole('region', { name: 'The markets' });
  await expect(markets.getByRole('heading', { name: 'The markets' })).toBeFocused();

  const india = markets.getByRole('table', { name: 'Close on Tuesday, 5 January' });
  await expect(india.getByRole('row', { name: /^Example 50/ })).toContainText('24,610.35 up 122.10 points, or 0.50%');
  await expect(markets.getByText('Example Bank rose 3%')).toBeVisible();
  await expect(markets.getByRole('heading', { name: 'United States' })).toBeVisible();

  await expect(markets.getByText("not advice from this brief")).toBeVisible();
  const calls = markets.getByRole('list', { name: 'Stocks to watch' }).getByRole('listitem');
  await expect(calls).toHaveCount(2);
  await expect(calls.first().getByRole('heading')).toHaveText('Example Motors Buy');
  await expect(calls.first()).toContainText('with a target of ₹2,050 against a price of ₹1,640. It expects');
  await expect(calls.first()).toContainText('Example Securities, 5 January. Example Times');
  await expect(calls.nth(1).getByRole('heading')).toHaveText('Example Chips Hold');
});

test('an older edition still shows its one-line market close', async ({ page, open }) => {
  const market = {
    text: 'The Example 50 closed at 24,610.35, up 122.10 points, or 0.50%.',
    as_of: 'Close on Tuesday, 5 January',
    publisher: 'Example Times',
    url: 'https://example-times.example/market-close',
  };
  await open('/', { today: today({ edition: edition({ market, markets: undefined, calls: undefined }) }) });
  await expect(page.getByRole('region', { name: 'The market close' })).toContainText('closed at 24,610.35');
  await expect(page.getByRole('region', { name: 'The markets' })).toHaveCount(0);
});

test('a line in "In one minute" jumps to its story', async ({ page, open }) => {
  await open();
  await page.getByRole('region', { name: 'In one minute' }).getByRole('link').nth(1).click();
  await expect(story(page, 2)).toBeInViewport();
  await expect(story(page, 2).getByRole('heading')).toBeFocused();

  // The address is the same the second time, and it still has to work.
  await page.evaluate(() => scrollTo({ top: 0 }));
  await expect(story(page, 2)).not.toBeInViewport();
  await page.getByRole('region', { name: 'In one minute' }).getByRole('link').nth(1).click();
  await expect(story(page, 2)).toBeInViewport();
});

test('a story shows its parts, with the original source first and links that give nothing away', async ({
  page,
  open,
}) => {
  await open();
  const two = story(page, 2);
  await expect(two.getByText('Cloud services')).toBeVisible();
  await expect(two.getByText('Why it matters')).toBeVisible();
  await expect(two.getByText('Happened on 5 January')).toBeVisible();
  const sources = two.getByRole('list', { name: 'Sources' }).getByRole('link');
  await expect(sources.first()).toContainText('Example Cloud Original');
  await expect(sources.nth(1)).toContainText('Example News Independent');
  await expect(sources.first()).toHaveAttribute('target', '_blank');
  await expect(sources.first()).toHaveAttribute('rel', 'noopener noreferrer');

  await two.getByRole('button', { name: /^Confirmed/ }).click();
  await expect(two.getByText('or two independent outlets do')).toBeVisible();
  await two.getByRole('button', { name: 'Why am I seeing this?' }).click();
  await expect(two.getByText('A change to prices, quotas or terms always gets in.')).toBeVisible();

  await expect(story(page, 7).getByText('Unconfirmed')).toBeVisible();
  await expect(story(page, 7).getByText('Started as a post on Example Forum')).toBeVisible();
  await expect(story(page, 5).getByText('Corrected on 6 January: The round was ₹120 crore.')).toBeVisible();
  await expect(story(page, 4).getByText('Text only')).toBeVisible();
});

test('a release shows what is known, and says so when a place was not checked', async ({ page, open }) => {
  await open();
  const table = story(page, 1).getByRole('table', { name: 'The model at a glance' });
  const row = (name: string) => table.getByRole('row', { name: new RegExp(`^${name}`) });
  await expect(row('Weights')).toContainText('Closed');
  await expect(row('Context size')).toContainText('1 million tokens');
  await expect(row('Price per million tokens')).toContainText('US$2 in, US$8 out');
  await expect(row('Microsoft Foundry')).toContainText('Yes');
  await expect(row('Google Cloud')).toContainText('No');
  await expect(row('Hugging Face')).toContainText('Not checked');
  await expect(row('Example Reasoning Test')).toContainText("The company's own test");
  await expect(row('Open Code Check')).toContainText('Independent test');
  await expect(row('Licence')).toHaveCount(0);
});

test('an outage shows what is affected, where, since when, and what to do', async ({ page, open }) => {
  await open();
  const facts = story(page, 3).getByRole('region', { name: 'The outage at a glance' });
  await expect(facts).toContainText('Builds and deployments. Code hosting kept working.');
  await expect(facts).toContainText('Everywhere');
  await expect(facts).toContainText('Yesterday at 2:10 pm');
  await expect(facts).toContainText('Fixed. Builds are starting normally');
  await expect(facts).toContainText('Start any build that was queued');
});

test('catching up is offered once and can be hidden', async ({ page, open }) => {
  await open('/', { today: today({ catch_up: catchUp }) });
  const block = page.getByRole('region', { name: 'Since you were last here' });
  await expect(block.getByRole('listitem')).toHaveCount(5);
  await expect(block).toContainText('30 December to 5 January');
  await block.getByRole('button', { name: 'Hide this' }).click();
  await expect(block).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(block).toHaveCount(0);
});

test('"Did I miss anything?" takes the question to Ask', async ({ page, open }) => {
  await open();
  await page.getByLabel('Did I miss anything?').fill('What about Example Chips?');
  await page.getByRole('main').getByRole('button', { name: 'Ask', exact: true }).click();
  await expect(page).toHaveURL(/\/ask\?q=/);
  await expect(page.getByRole('textbox', { name: 'Your question' })).toHaveValue('What about Example Chips?');
});

test('someone who can only read sees no votes, saves, questions or settings', async ({ page, open }) => {
  const world = await open('/', { me: me({ owner: false }) });
  await expect(page.getByRole('article')).toHaveCount(8);
  await expect(page.getByRole('button', { name: /^(Like|Dislike|Save)/ })).toHaveCount(0);
  await expect(page.getByLabel('Did I miss anything?')).toHaveCount(0);
  await expect(page.getByRole('link', { name: /^(Ask|Settings)$/ })).toHaveCount(0);
  await page.getByRole('button', { name: 'Play', exact: true }).click();
  await page.clock.runFor(5000);
  await page.getByRole('button', { name: 'Pause', exact: true }).first().click();
  expect(world.calls.filter((call) => call.method !== 'GET')).toEqual([]);
});

test('every request says it comes from the app', async ({ page, open }) => {
  const world = await open();
  await expect(page.getByRole('article')).toHaveCount(8);
  expect(world.calls.length).toBeGreaterThan(1);
  for (const call of world.calls) expect(call.header, call.path).toBe('daily-news-brief');
});

test('text from a source is never treated as a page or a link to run', async ({ page, open }) => {
  const nasty = edition();
  const [first] = nasty.stories;
  if (first?.sources[0]) {
    first.headline = '<img src=x onerror=alert(1)> Example headline';
    first.sources[0].url = 'javascript:alert(1)';
  }
  await open('/', { today: today({ edition: nasty }) });
  await expect(story(page, 1).getByRole('heading')).toContainText('<img src=x onerror=alert(1)>');
  await expect(page.locator('a[href^="javascript:"], main img')).toHaveCount(0);
});

test('moving to another screen puts the keyboard and the reader at its heading', async ({ page, open }) => {
  await open();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to the page' })).toBeFocused();
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Weekly reads' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Weekly reads' })).toBeFocused();
  await expect(page).toHaveTitle('Weekly reads - Daily News Brief');
});

test('going back returns to the same place on the page', async ({ page, open }) => {
  // Even when the address names another story.
  await open(`/#${TODAY}-02`);
  await story(page, 5).scrollIntoViewIfNeeded();
  const before = await page.evaluate(() => scrollY);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Weekly reads' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Weekly reads' })).toBeVisible();
  await page.goBack();
  await expect.poll(() => page.evaluate(() => scrollY)).toBeCloseTo(before, -1);
});

test('the first screen needs less than 110 KB of script', async ({ page, open }) => {
  const scripts: Promise<Buffer>[] = [];
  page.on('response', (reply) => {
    if (reply.request().resourceType() === 'script') scripts.push(reply.body());
  });
  await open();
  await expect(page.getByRole('article')).toHaveCount(8);
  const sizes = (await Promise.all(scripts)).map((script) => gzipSync(script).length);
  expect(sizes.reduce((a, b) => a + b, 0)).toBeLessThan(110 * 1024);
});
