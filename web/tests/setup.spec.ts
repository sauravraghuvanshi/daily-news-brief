import type { Page } from '@playwright/test';
import { draft, me, profile, TODAY } from './fixtures.ts';
import { expect, sent, test } from './helpers.ts';

const newcomer = { me: me({ set_up: false }) };
const next = (page: Page) => page.getByRole('button', { name: 'Next' }).click();

async function answerEverything(page: Page): Promise<void> {
  await page.getByLabel('Your work').fill('I run product at a small software company.');
  await next(page);
  await page.getByLabel('In your own words').fill('AI models and cloud prices');
  await next(page);
  await page.getByLabel('Time').fill('07:45');
  await page.getByRole('checkbox', { name: 'Saturday' }).check();
  await page.getByLabel('How long is the drive?').fill('25');
  await next(page);
  await page.getByRole('radio', { name: 'English, as in the UK' }).check();
  await page.getByRole('radio', { name: 'Indian, MAI-Voice' }).check();
  await next(page);
  await page.getByLabel('Names').fill('Meera Example\nDev Example\nKiran Example');
}

test('four questions become a plan, and the plan becomes the first brief', async ({ page, open }) => {
  const world = await open('/', newcomer);
  await expect(page).toHaveURL('/setup');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('What do you do, and who do you help?');
  await expect(page.getByLabel('Your first name')).toHaveValue('Asha');
  await answerEverything(page);
  await expect(page.getByText('It never opens or copies anything from social networks.')).toBeVisible();
  await page.getByRole('button', { name: 'Build my plan' }).click();

  await expect(page.getByRole('heading', { level: 1 })).toHaveText("Here's your plan");
  expect(sent(world, 'POST', '/api/setup/draft')).toEqual([
    {
      first_name: 'Asha',
      work: 'I run product at a small software company.',
      follow: 'AI models and cloud prices',
      leave_at: '07:45',
      days: ['mon', 'tue', 'wed', 'thu', 'fri', 'sat'],
      drive_minutes: 25,
      language: 'en-GB',
      voices: 'mai-in',
      people: 'Meera Example\nDev Example\nKiran Example',
      timezone: 'Asia/Kolkata',
    },
  ]);

  const sources = page.getByRole('region', { name: 'Sources it found for you' });
  await expect(sources).toContainText('Works. Newest: Introducing Example-1, yesterday');
  await expect(sources).toContainText('Left out. The page opened, but no articles were found on it.');
  const people = page.getByRole('region', { name: 'People you follow' });
  await expect(people.getByRole('heading', { level: 3 })).toHaveText([
    'Found',
    'Covered by another source',
    'Only on social media',
  ]);
  await expect(people).toContainText('Example Wire carries what they say');
  await people.getByRole('button', { name: 'Add Meera Example' }).click();
  await page.getByRole('button', { name: 'Edit Something different' }).click();
  await page.getByRole('button', { name: 'Remove', exact: true }).click();

  await page.getByRole('button', { name: 'Make my first brief' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Making your first brief');
  await expect(page.getByText('Now: writing and checking 10 stories.')).toBeVisible();
  await expect(page.getByText('You can leave and come back.')).toBeVisible();
  const [saved] = sent(world, 'PUT', '/api/profile') as ReturnType<typeof profile>[];
  expect(saved?.topics.map((topic) => topic.id)).toEqual([
    'ai-labs',
    'cloud',
    'agents',
    'security',
    'india-startups',
    'discussion',
  ]);
  expect(sent(world, 'POST', '/api/sources')).toEqual([{ url: 'https://cloud-notes.example/', topics: ['ai-labs'] }]);
  expect(sent(world, 'POST', '/api/build')).toEqual([{ kind: 'daily' }]);

  world.me = me();
  world.answers[`GET /api/progress/${TODAY}`] = () => ({ json: { id: TODAY, status: 'done', now: '', done: 9 } });
  await page.clock.runFor(3500);
  await page.getByRole('button', { name: 'Open it' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Wednesday 6 January');
});

test('Back keeps the answers, and so does closing the page', async ({ page, open }) => {
  await open('/setup', newcomer);
  await page.getByLabel('Your work').fill('I run product.');
  await next(page);
  await page.getByRole('link', { name: 'Back' }).click();
  await expect(page.getByLabel('Your work')).toHaveValue('I run product.');
  await page.reload();
  await expect(page.getByLabel('Your work')).toHaveValue('I run product.');
});

test('a plan that does not come through can be tried again', async ({ page, open }) => {
  const message = "The setup guide didn't answer. Try again in a minute.";
  const world = await open('/setup', {
    ...newcomer,
    answers: { 'POST /api/setup/draft': () => ({ status: 503, json: { message } }) },
  });
  await answerEverything(page);
  await page.getByRole('button', { name: 'Build my plan' }).click();
  await expect(page.getByRole('alert')).toContainText(`${message} Your answers are safe.`);
  world.answers = { 'POST /api/setup/draft': () => ({ json: draft() }) };
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText("Here's your plan");
});

test('a first brief that stops can be started again', async ({ page, open }) => {
  const world = await open('/setup?step=file', newcomer);
  world.answers[`GET /api/progress/${TODAY}`] = () => ({ json: { id: TODAY, status: 'failed', now: '', done: 4 } });
  await page.getByLabel('Or paste its text').fill('version: 1');
  await page.getByRole('button', { name: 'Use this profile' }).click();
  await expect(page.getByRole('alert')).toContainText("It didn't finish. Your answers and your plan are saved");
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect.poll(() => sent(world, 'POST', '/api/build')).toHaveLength(2);
});
