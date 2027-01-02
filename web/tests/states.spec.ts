/** The mornings that don't go to plan. An old edition must never pass for today's. */

import { edition, me, today, TODAY } from './fixtures.ts';
import { day, expect, sent, test, view } from './helpers.ts';

const yesterday = edition({ id: '2027-01-05' });
const heading = 'The last edition Tuesday 5 January';

test('before it is due, yesterday is dated and today is promised', async ({ page, open }) => {
  const world = await open('/', {
    today: today({ state: 'waiting', edition: yesterday, expected: '2027-01-06T02:45:00Z' }),
  });
  await expect(day(page)).toHaveText(heading);
  await expect(page.getByText("Today's brief is due at 8:15 am.")).toBeVisible();
  await expect(page.getByText('Ready yesterday at 7:12 am.')).toBeVisible();
  await expect(page.getByRole('heading', { name: "That's the whole edition." })).toBeVisible();

  // The new one takes its place by itself.
  world.today = today();
  await page.clock.runFor(31_000);
  await expect(day(page)).toHaveText('Wednesday 6 January');
});

test('a new edition does not move the page under someone who is reading', async ({ page, open }) => {
  const world = await open('/', {
    today: today({ state: 'waiting', edition: yesterday, expected: '2027-01-06T02:45:00Z' }),
  });
  await page.getByRole('article').nth(4).scrollIntoViewIfNeeded();
  world.today = today();
  await page.clock.runFor(31_000);
  await expect(page.getByText("Today's brief is ready.")).toBeInViewport();
  await expect(day(page)).toHaveText(heading);
  await page.getByRole('button', { name: 'Open it' }).click();
  await expect(day(page)).toHaveText('Wednesday 6 January');
});

test('while it is being made, the step is said in plain words', async ({ page, open }) => {
  const building = { id: TODAY, status: 'running' as const, now: 'Writing and checking 10 stories', done: 3 };
  await open('/', {
    today: today({ state: 'building', edition: yesterday, expected: '2027-01-06T02:45:00Z', building }),
  });
  await expect(page.getByText('Now: writing and checking 10 stories.')).toBeVisible();
  await expect(
    page.getByText('It should be ready by 8:15 am. Below is the last one, from Tuesday 5 January.'),
  ).toBeVisible();
  await expect(day(page)).toHaveText(heading);
});

test('when it is late, the page says so', async ({ page, open }) => {
  await open('/', { today: today({ state: 'late', edition: yesterday, expected: '2027-01-06T02:00:00Z' }) });
  await expect(page.getByText("Today's brief is running late.")).toBeVisible();
  await expect(page.getByText('It was due at 7:30 am, and the app is still trying.')).toBeVisible();
  await expect(day(page)).toHaveText(heading);
});

test('when it failed, the owner can make it again', async ({ page, open }) => {
  const world = await open('/', {
    today: today({ state: 'failed', edition: yesterday, expected: '2027-01-06T00:30:00Z' }),
  });
  await expect(page.getByText("Today's brief didn't finish.")).toBeVisible();
  await expect(day(page)).toHaveText(heading);
  await page.getByRole('button', { name: "Make today's brief now" }).click();
  await expect.poll(() => sent(world, 'POST', '/api/build')).toEqual([{ kind: 'daily' }]);
});

test('the brief is never mixed up with a weekly review that is still to come', async ({ page, open }) => {
  const expected = '2027-01-06T02:45:00Z';
  const world = await open('/', { today: today({ state: 'waiting', expected, expects: 'weekly' }) });
  await expect(page.getByText("This week's review is due at 8:15 am.")).toBeVisible();
  await expect(page.getByText('Below is the last one')).toHaveCount(0);
  world.today = today({ state: 'failed', expected, expects: 'weekly' });
  await page.reload();
  await page.getByRole('button', { name: "Make this week's review now" }).click();
  await expect.poll(() => sent(world, 'POST', '/api/build')).toEqual([{ kind: 'weekly' }]);

  // The owner can also ask for a day that was missed.
  const building = { id: '2027-01-04', status: 'running' as const, now: 'Reading the sources', done: 1 };
  world.today = today({ state: 'building', building, expects: 'daily' });
  await page.reload();
  await expect(page.getByText('Another edition is being made.')).toBeVisible();
});

test('on a day without a brief, the last one is still dated', async ({ page, open }) => {
  await open('/', { today: today({ edition: yesterday }) });
  await expect(page.getByText("There's no brief today.")).toBeVisible();
  await expect(day(page)).toHaveText(heading);
});

test('before the first brief, the page says when it comes', async ({ page, open }) => {
  await open('/', { today: today({ state: 'none', edition: null, expected: '2027-01-06T02:45:00Z' }) });
  await expect(page.getByRole('heading', { level: 2 })).toHaveText('No brief yet');
  await expect(page.getByText('The first one is due at 8:15 am.')).toBeVisible();
  await expect(page.getByRole('button', { name: "Make today's brief now" })).toBeVisible();
});

test('a first brief that is late or failed does not promise an older one', async ({ page, open }) => {
  const world = await open('/', { today: today({ state: 'late', edition: null, expected: '2027-01-06T02:00:00Z' }) });
  await expect(page.getByText('Your first brief is running late. It was due at 7:30 am')).toBeVisible();
  world.today = today({ state: 'failed', edition: null, expected: '2027-01-06T00:30:00Z' });
  await page.reload();
  await expect(page.getByText("Your first brief didn't finish.")).toBeVisible();
});

test('an answer that fails can be tried again', async ({ page, open }) => {
  const words = 'Something went wrong on our side. Try again in a minute.';
  const world = await open('/', { answers: { 'GET /api/today': () => ({ status: 500, json: { message: words } }) } });
  await expect(page.getByRole('alert')).toContainText(words);
  world.answers = {};
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(day(page)).toHaveText('Wednesday 6 January');
});

test('a view that will not open leaves the others alone', async ({ page, open }) => {
  await page.route('**/assets/days-*.js', (route) => route.abort());
  await open('/');
  await view(page, 'Past days').click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText("This screen didn't open");
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Daily brief' }).click();
  await expect(day(page)).toHaveText('Wednesday 6 January');
});

test('someone signed out is told, and can sign in to the same screen', async ({ page, open }) => {
  await open('/archive', {
    answers: { 'GET /api/me': () => ({ status: 401, json: { message: 'Sign in to open your brief.' } }) },
  });
  await expect(page.getByRole('heading', { level: 1 })).toHaveText("You've been signed out.");
  await expect(page.getByRole('link', { name: 'Sign in' })).toHaveAttribute(
    'href',
    '/.auth/login/aad?post_login_redirect_uri=%2Farchive',
  );
});

test('a redirect to the sign-in page counts as signed out too', async ({ page, open }) => {
  const world = await open();
  await expect(page.getByRole('article')).toHaveCount(8);
  world.answers['GET /api/editions'] = () => ({ status: 302, headers: { Location: 'https://login.example/' } });
  await view(page, 'Past days').click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText("You've been signed out.");
});

test('someone who is not allowed in sees the reason', async ({ page, open }) => {
  const message = 'This brief belongs to someone else. Ask its owner to add you.';
  await open('/', { answers: { 'GET /api/me': () => ({ status: 403, json: { message } }) } });
  await expect(page.getByText(message)).toBeVisible();
  await expect(page.getByRole('link', { name: 'Sign in as someone else' })).toBeVisible();
});

test('a reader of a brief with no profile is asked to come back', async ({ page, open }) => {
  await open('/', { me: me({ owner: false, set_up: false }) });
  await expect(page.getByRole('heading', { level: 1 })).toHaveText("This brief isn't set up yet");
});

test('an address with nothing behind it leads back to today', async ({ page, open }) => {
  await open('/nothing-here');
  await page.getByRole('link', { name: "Go to today's brief" }).click();
  await expect(day(page)).toHaveText('Wednesday 6 January');
});
