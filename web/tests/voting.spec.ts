import { TODAY } from './fixtures.ts';
import { expect, sent, story, test } from './helpers.ts';

const votes = '/api/votes';

test('a like is saved at once, and a second tap takes it back', async ({ page, open }) => {
  const world = await open();
  const two = story(page, 2);
  await two.getByRole('button', { name: 'Like, story 2', exact: true }).click();
  await expect(two.getByRole('button', { name: 'Liked, story 2', exact: true })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect
    .poll(() => sent(world, 'POST', votes))
    .toEqual([{ story: `${TODAY}-02`, vote: 'like', reason: '', source: 'app' }]);
  await two.getByRole('button', { name: 'Liked, story 2', exact: true }).click();
  await expect(two.getByRole('button', { name: 'Like, story 2', exact: true })).toHaveAttribute(
    'aria-pressed',
    'false',
  );
  await expect.poll(() => sent(world, 'DELETE', `${votes}/${TODAY}-02`)).toHaveLength(1);
});

test('a dislike is saved first, then one optional question adds the reason', async ({ page, open }) => {
  const world = await open();
  await story(page, 2).getByRole('button', { name: 'Dislike, story 2', exact: true }).click();
  const question = page.getByRole('group', { name: 'Want to say why?' });
  await expect(question.getByRole('button')).toHaveText([
    'Not for me',
    'Already knew it',
    'Too basic',
    "Don't trust the source",
  ]);
  await expect.poll(() => sent(world, 'POST', votes)).toHaveLength(1);
  await question.getByRole('button', { name: 'Already knew it' }).click();
  await expect(question).toHaveCount(0);
  await expect.poll(() => sent(world, 'POST', votes)).toHaveLength(2);
  expect(sent(world, 'POST', votes)).toEqual([
    { story: `${TODAY}-02`, vote: 'dislike', reason: '', source: 'app' },
    { story: `${TODAY}-02`, vote: 'dislike', reason: 'already_knew', source: 'app' },
  ]);
});

test('the question leaves by itself after eight seconds, but waits while it is in use', async ({ page, open }) => {
  await open();
  await story(page, 2).getByRole('button', { name: 'Dislike, story 2', exact: true }).click();
  const question = page.getByRole('group', { name: 'Want to say why?' });
  await question.getByRole('button', { name: 'Too basic' }).focus();
  await page.clock.runFor(20_000);
  await expect(question).toBeVisible();
  await story(page, 2).getByRole('button', { name: 'Save, story 2', exact: true }).focus();
  await page.clock.runFor(9000);
  await expect(question).toHaveCount(0);
  await expect(story(page, 2).getByRole('button', { name: 'Disliked, story 2', exact: true })).toBeVisible();
});

test('a vote that does not save goes back, and says why', async ({ page, open }) => {
  const refuse = () => ({ status: 500, json: { message: 'Something went wrong on our side. Try again in a minute.' } });
  await open('/', { answers: { 'POST /api/votes': refuse } });
  await story(page, 2).getByRole('button', { name: 'Like, story 2', exact: true }).click();
  await expect(story(page, 2).getByRole('alert')).toHaveText(
    "That didn't save. Something went wrong on our side. Try again in a minute.",
  );
  await expect(story(page, 2).getByRole('button', { name: 'Like, story 2', exact: true })).toHaveAttribute(
    'aria-pressed',
    'false',
  );
});

test('saving a story keeps its link', async ({ page, open }) => {
  const world = await open();
  await story(page, 6).getByRole('button', { name: 'Save, story 6', exact: true }).click();
  await expect(story(page, 6).getByRole('button', { name: 'Saved, story 6', exact: true })).toBeVisible();
  await expect.poll(() => sent(world, 'POST', '/api/saved')).toEqual([{ story: `${TODAY}-06` }]);
});

test('saved links copy as a title with its full address under it', async ({ page, context, open }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await open('/saved');
  await page.getByRole('button', { name: 'Copy all as text' }).click();
  await expect(page.getByRole('button', { name: 'Copied' })).toBeVisible();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied.replaceAll('\r', '')).toBe(
    [
      'ExampleLab releases Example-1 with lower prices and a million-token context\nhttps://examplelab.example/introducing-example-1',
      'Example Cloud ends free outbound data for small accounts from 1 March\nhttps://example-cloud.example/changes-to-outbound-data-pricing',
    ].join('\n\n'),
  );
  await page.getByRole('button', { name: /^Remove ExampleLab/ }).click();
  await expect(page.getByRole('link', { name: /ExampleLab releases/ })).toHaveCount(0);
});
