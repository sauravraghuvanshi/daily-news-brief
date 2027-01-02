import { answer, TODAY } from './fixtures.ts';
import { expect, sent, sound, story, test } from './helpers.ts';
import { pretendToTalk, tell } from './talk-fake.ts';

const talkButton = { name: 'Talk instead' };
const isOn = { name: 'The microphone is on' };
const work = '/api/live/talk1/work';

test('a question gets an answer with its sources, and stays only until the page is reloaded', async ({
  page,
  open,
}) => {
  let finish: () => void = () => undefined;
  const held = new Promise<void>((done) => {
    finish = done;
  });
  const slow = async () => {
    await held;
    return { json: answer };
  };
  const world = await open('/ask', { answers: { 'POST /api/ask': slow } });
  await page.getByRole('textbox', { name: 'Your question' }).fill('How much does Example-1 cost?');
  await page.getByRole('main').getByRole('button', { name: 'Ask', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('This takes 5 to 15 seconds.');
  finish();
  const reply = page.getByRole('article');
  await expect(reply.getByRole('heading')).toHaveText('How much does Example-1 cost?');
  await expect(reply).toContainText('Example-1 costs US$2 per million input tokens');
  await expect(reply.getByRole('link').first()).toContainText('Introducing Example-1');
  await expect(reply.getByRole('link').first()).toContainText('examplelab.example, 5 January');
  expect(sent(world, 'POST', '/api/ask')).toEqual([{ question: 'How much does Example-1 cost?' }]);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'For example' })).toBeVisible();
  await expect(page.getByRole('article')).toHaveCount(0);
});

test('an example question can be tapped, and a refusal is shown in its own words', async ({ page, open }) => {
  const message = "That's a lot at once. Try again in a minute.";
  await open('/ask', { answers: { 'POST /api/ask': () => ({ status: 429, json: { message } }) } });
  await page.getByRole('button', { name: "What's new in AI models and labs this week?" }).click();
  await expect(page.getByRole('alert')).toHaveText(message);
});

test('a talk shows the microphone is on, both sides, and the links it finds', async ({ page, open }) => {
  await pretendToTalk(page);
  const world = await open('/ask');
  await expect(page.getByRole('heading', isOn)).toHaveCount(0);
  await page.getByRole('button', talkButton).click();
  await expect(page.getByRole('heading', isOn)).toBeVisible();
  await expect(page.getByText(/^(10:00|9:5\d) left$/)).toBeVisible();
  expect(await page.evaluate(() => window.talk.micOn())).toBe(true);

  // The last words can arrive just after the voice asks for help.
  await tell(
    page,
    { type: 'session.input_transcript.delta', delta: 'How much does ' },
    { type: 'session.delegation.created', delegation: { id: 'd1' } },
    { type: 'session.input_transcript.delta', delta: 'Example-1 cost?' },
  );
  await page.clock.runFor(500);
  await expect(page.getByRole('link', { name: /Introducing Example-1/ })).toBeVisible();
  expect(sent(world, 'POST', work)).toEqual([
    { said: 'How much does Example-1 cost?', before: ['reader: How much does Example-1 cost?'], playing: '' },
  ]);
  expect(await page.evaluate(() => window.talk.sent)).toEqual([
    { type: 'session.commentary.append', delegation_id: 'd1', content: answer.answer },
  ]);

  await tell(
    page,
    { type: 'session.output_transcript.delta', delta: 'It costs ' },
    { type: 'session.output_transcript.delta', delta: 'two dollars.' },
  );
  await expect(page.getByLabel("What's being said")).toContainText('Brief It costs two dollars.');

  await page.getByRole('button', { name: 'End' }).click();
  await expect(page.getByRole('heading', { name: 'The microphone is off' })).toBeVisible();
  expect(await page.evaluate(() => window.talk.micOn())).toBe(false);
  await expect(page.getByText('How much does Example-1 cost?')).toHaveCount(0);
  await expect.poll(() => sent(world, 'POST', '/api/live/talk1/end')).toHaveLength(1);
});

test('a talk pauses the podcast, and can start a story when it ends', async ({ page, open }) => {
  await pretendToTalk(page);
  const reply = { say: 'Playing story 5.', links: [], action: { type: 'play', story: `${TODAY}-05` } };
  await open('/', { answers: { [`POST ${work}`]: () => ({ json: reply }) } });
  await page.getByRole('button', { name: /^Story 2:/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(58);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Ask' }).click();
  await page.getByRole('button', talkButton).click();
  await expect(page.getByRole('heading', isOn)).toBeVisible();
  expect((await sound(page)).paused).toBe(true);

  await tell(
    page,
    { type: 'session.input_transcript.delta', delta: 'Play story five' },
    { type: 'session.delegation.created', delegation: { id: 'd1' } },
  );
  await page.clock.runFor(500);
  await expect.poll(() => page.evaluate(() => window.talk.sent.length)).toBe(1);
  await page.clock.runFor(2000);
  await expect(page.getByRole('heading', isOn)).toHaveCount(0);
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(130);
  expect((await sound(page)).paused).toBe(false);
});

test('a story can be played by voice when the app was opened on this screen', async ({ page, open }) => {
  await pretendToTalk(page);
  const reply = { say: 'Playing story 5.', links: [], action: { type: 'play', story: `${TODAY}-05` } };
  await open('/ask', { answers: { [`POST ${work}`]: () => ({ json: reply }) } });
  await page.getByRole('button', talkButton).click();
  await expect(page.getByRole('heading', isOn)).toBeVisible();
  await tell(
    page,
    { type: 'session.input_transcript.delta', delta: 'Play story five' },
    { type: 'session.delegation.created', delegation: { id: 'd1' } },
  );
  await page.clock.runFor(500);
  await expect.poll(() => page.evaluate(() => window.talk.sent.length)).toBe(1);
  await page.clock.runFor(2000);
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(130);
  expect((await sound(page)).paused).toBe(false);
});

test('a like made by voice shows on the story', async ({ page, open }) => {
  await pretendToTalk(page);
  const reply = { say: 'Done.', links: [], action: { type: 'voted', story: `${TODAY}-02`, vote: 'like' } };
  const world = await open('/', { answers: { [`POST ${work}`]: () => ({ json: reply }) } });
  await expect(page.getByRole('article')).toHaveCount(8);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Ask' }).click();
  await page.getByRole('button', talkButton).click();
  await expect(page.getByRole('heading', isOn)).toBeVisible();
  world.today = { ...world.today, votes: { [`${TODAY}-02`]: { vote: 'like', reason: '' } } };
  await tell(
    page,
    { type: 'session.input_transcript.delta', delta: 'Yes' },
    { type: 'session.delegation.created', delegation: { id: 'd1' } },
  );
  await page.clock.runFor(500);
  await expect.poll(() => page.evaluate(() => window.talk.sent.length)).toBe(1);

  // Leaving the screen ends the talk.
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Daily brief' }).click();
  await expect(story(page, 2).getByRole('button', { name: 'Liked, story 2', exact: true })).toBeVisible();
  await expect.poll(() => page.evaluate(() => window.talk.micOn())).toBe(false);
  await expect.poll(() => sent(world, 'POST', '/api/live/talk1/end')).toHaveLength(1);
});

test('a talk that ends by itself says why', async ({ page, open }) => {
  await pretendToTalk(page);
  await open('/ask');
  await page.getByRole('button', talkButton).click();
  await expect(page.getByRole('heading', isOn)).toBeVisible();
  await page.evaluate(() => window.talk.hangUp());
  await expect(page.getByText('It stops by itself after 60 seconds of silence.')).toBeVisible();
  await page.getByRole('button', { name: 'Back to questions' }).click();
  await expect(page.getByRole('textbox', { name: 'Your question' })).toBeVisible();
});

test('a blocked microphone or a server that says no leads back to typing', async ({ page, open }) => {
  await pretendToTalk(page, false);
  await open('/ask');
  await page.getByRole('button', talkButton).click();
  await expect(page.getByText('The microphone is off or blocked.')).toBeVisible();
  await page.getByRole('button', { name: 'Type a question instead' }).click();
  await expect(page.getByRole('textbox', { name: 'Your question' })).toBeVisible();
});

test('a talk that cannot start gives the reason from the server', async ({ page, open }) => {
  await pretendToTalk(page);
  const message = "You've used today's talk time. It starts again tomorrow.";
  await open('/ask', { answers: { 'POST /api/live/session': () => ({ status: 429, json: { message } }) } });
  await page.getByRole('button', talkButton).click();
  await expect(page.getByText(message)).toBeVisible();
  expect(await page.evaluate(() => window.talk.micOn())).toBe(false);
});
