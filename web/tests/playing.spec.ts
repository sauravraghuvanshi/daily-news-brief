import { edition, me, SECONDS, today, TODAY } from './fixtures.ts';
import { expect, sent, slider, sound, story, test } from './helpers.ts';

const play = 'Play';

test('plays, pauses, and remembers the speed', async ({ page, open }) => {
  await open();
  await page.getByRole('button', { name: play, exact: true }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(0.2);
  expect((await sound(page)).source).toContain(`/api/editions/${TODAY}/audio.mp3`);

  await page.getByLabel('Speed').selectOption('1.5');
  await expect.poll(async () => (await sound(page)).rate).toBe(1.5);
  await page.getByRole('button', { name: 'Pause', exact: true }).click();
  await expect.poll(async () => (await sound(page)).paused).toBe(true);

  await page.reload();
  await expect(page.getByLabel('Speed')).toHaveValue('1.5');
});

test('a number under the wave plays its story, and the page shows which one', async ({ page, open }) => {
  await open();
  const numbers = page.getByRole('toolbar', { name: 'Play a story by its number' }).getByRole('button');
  // Story 4 has no recording, so it has no number to tap.
  await expect(numbers).toHaveText(['1', '2', '3', '5', '6', '7', '8']);
  await numbers.nth(1).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(58);
  await expect(numbers.nth(1)).toHaveAttribute('aria-current', 'true');
  await expect(story(page, 2)).toHaveClass(/current/);
  await expect(story(page, 2).getByRole('button', { name: 'Pause, story 2' })).toBeVisible();
  await expect(slider(page)).toHaveAttribute('aria-valuetext', /of 5 minutes 7 seconds\. Story 2: Example Cloud/);
  const title = await page.evaluate(() => navigator.mediaSession.metadata?.title);
  expect(title).toContain('Example Cloud ends free outbound data');
});

test('Listen on a story does the same', async ({ page, open }) => {
  await open();
  await story(page, 5).getByRole('button', { name: 'Listen 36 sec, story 5' }).click();
  await expect.poll(async () => Math.floor((await sound(page)).time)).toBeGreaterThanOrEqual(130);
  await expect(story(page, 5)).toHaveClass(/current/);
});

test('the wave can be dragged, and says what is under the finger', async ({ page, open }) => {
  await open();
  const box = await slider(page).boundingBox();
  if (!box) throw new Error('The wave is missing');
  const y = box.y + box.height / 2;
  await page.mouse.move(box.x + 3, y);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2, y, { steps: 6 });
  await expect(page.locator('.times-now')).toContainText('Example Foods raises');
  expect((await sound(page)).source).toBe('');
  await page.mouse.up();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(130);
  expect((await sound(page)).time).toBeLessThan(170);
});

test('the wave works from the keyboard', async ({ page, open }) => {
  await open();
  await slider(page).focus();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowRight');
  await expect(slider(page)).toHaveAttribute('aria-valuenow', '10');
  await page.keyboard.press('PageDown');
  await expect(slider(page)).toHaveAttribute('aria-valuetext', /^22 seconds .* Story 1: /);
  await page.keyboard.press('End');
  await expect(slider(page)).toHaveAttribute('aria-valuenow', String(SECONDS - 1));
  await page.keyboard.press('Home');
  await expect(slider(page)).toHaveAttribute('aria-valuenow', '0');
  expect((await sound(page)).source, 'moving the place does not start the sound').toBe('');

  const toolbar = page.getByRole('toolbar', { name: 'Play a story by its number' });
  await toolbar.getByRole('button').first().focus();
  await page.keyboard.press('ArrowRight');
  await expect(toolbar.getByRole('button', { name: /^Story 2/ })).toBeFocused();
});

test('back and forward move 15 seconds, and next and previous move a story', async ({ page, open }) => {
  await open();
  await page.getByRole('button', { name: /^Story 2:/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(58);
  await page.getByRole('button', { name: 'Pause', exact: true }).click();
  const from = (await sound(page)).time;
  await page.getByRole('button', { name: 'Forward 15 seconds' }).click();
  expect((await sound(page)).time).toBeCloseTo(from + 15, 0);
  await page.getByRole('button', { name: 'Back 15 seconds' }).click();
  expect((await sound(page)).time).toBeCloseTo(from, 0);
  await page.getByRole('button', { name: 'Next story' }).click();
  expect((await sound(page)).time).toBeCloseTo(94, 0);
  await page.getByRole('button', { name: 'Previous story' }).click();
  expect((await sound(page)).time).toBeCloseTo(58, 0);
});

test('the transcript follows the sound, and a line jumps to its place', async ({ page, open }) => {
  await open();
  await page.getByRole('button', { name: /^Story 2:/ }).click();
  await page.getByRole('button', { name: 'Transcript' }).click();
  const box = page.getByRole('region', { name: 'Transcript' });
  await expect(box.locator('[aria-current]')).toContainText('Example Cloud will charge small accounts');
  await expect(box.locator('[aria-current]')).toBeInViewport();

  await box.getByRole('button', { name: /So what does it mean for you\? If a release was due/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(117);

  // Once the reader scrolls away, the page leaves them where they are.
  await box.focus();
  await page.keyboard.press('Home');
  await expect(page.getByRole('button', { name: "Back to the line that's playing" })).toBeVisible();
  await page.getByRole('button', { name: "Back to the line that's playing" }).click();
  await expect(box.locator('[aria-current]')).toBeInViewport();
});

test('the transcript can be closed, and left open on the way out', async ({ page, open }) => {
  await open();
  const button = page.getByRole('button', { name: 'Transcript' });
  const box = page.getByRole('region', { name: 'Transcript' });
  await button.click();
  await expect(box).toBeInViewport();
  await button.click();
  await expect(box).toHaveCount(0);
  await expect(page.getByRole('article')).toHaveCount(8);
  await button.click();
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Weekly reads' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Weekly reads');
});

test('sound carries on to other screens, with a small player at the bottom', async ({ page, open }) => {
  await open();
  await story(page, 6).scrollIntoViewIfNeeded();
  await expect(page.locator('.dock')).toContainText('Listen to this brief');
  await page.getByRole('button', { name: /^Story 2:/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(58.2);
  await expect(page.locator('.dock')).toHaveCount(0);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Outages' }).click();
  await expect(page.locator('.dock')).toContainText('2 Example Cloud ends free outbound data');
  const { time, paused } = await sound(page);
  expect(paused).toBe(false);
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(time);
  await page.locator('.dock').getByRole('link').click();
  await expect(page).toHaveURL(new RegExp(`/#${TODAY}-02$`));
  // It opens at the story, with no long scroll on the way.
  await expect.poll(() => story(page, 2).evaluate((s) => Math.abs(s.getBoundingClientRect().top))).toBeLessThan(60);
});

test('starts where the reader stopped, and saves the new place', async ({ page, open }) => {
  const world = await open('/', { today: today({ position: 134 }) });
  await expect(page.getByText('You stopped here. 3 min left.')).toBeVisible();
  await page.getByRole('button', { name: 'Carry on listening' }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(134);
  await page.getByRole('button', { name: 'Pause', exact: true }).first().click();
  const path = `/api/editions/${TODAY}/position`;
  await expect.poll(() => sent(world, 'POST', path).length).toBe(1);
  expect((sent(world, 'POST', path)[0] as { seconds: number }).seconds).toBeGreaterThanOrEqual(134);

  // While it plays, the place is saved every 15 seconds.
  await page.getByRole('button', { name: play, exact: true }).first().click();
  await page.getByRole('button', { name: 'Forward 15 seconds' }).click();
  await expect.poll(() => sent(world, 'POST', path).length).toBeGreaterThan(1);
  expect(sent(world, 'POST', `/api/editions/${TODAY}/opened`)).toHaveLength(1);
});

test('a quick skip and a replay teach the app, once for each story', async ({ page, open }) => {
  const world = await open();
  const votes = () => sent(world, 'POST', '/api/votes');
  await page.getByRole('button', { name: /^Story 1:/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(22);
  await page.getByRole('button', { name: 'Next story' }).click();
  await expect.poll(votes).toEqual([{ story: `${TODAY}-01`, vote: 'skip', reason: '', source: 'app' }]);
  await page.getByRole('button', { name: 'Previous story' }).click();
  await page.getByRole('button', { name: 'Next story' }).click();

  // Hear more than half of story 2, quickly, then go back to its start.
  await page.locator('#root > audio').evaluate((audio: HTMLAudioElement) => {
    audio.playbackRate = 8;
  });
  await expect.poll(async () => (await sound(page)).time, { timeout: 15_000 }).toBeGreaterThan(80);
  await page.getByRole('button', { name: 'Previous story' }).click();
  await expect.poll(votes).toHaveLength(2);
  expect(votes()[1]).toMatchObject({ story: `${TODAY}-02`, vote: 'replay' });
});

test('skips teach nothing when the reader has turned that off', async ({ page, open }) => {
  const world = await open('/', { me: me({ learn_from_skips: false }) });
  await page.getByRole('button', { name: /^Story 1:/ }).click();
  await expect.poll(async () => (await sound(page)).time).toBeGreaterThan(22);
  await page.getByRole('button', { name: 'Next story' }).click();
  await expect(story(page, 2)).toHaveClass(/current/);
  expect(sent(world, 'POST', '/api/votes')).toEqual([]);
});

test('text that arrives before its audio says so, and picks the audio up when it is ready', async ({ page, open }) => {
  let status = 'text';
  const world = await open('/', {
    today: today({ edition: edition({ audio: null, audio_note: '' }) }),
    answers: { [`GET /api/progress/${TODAY}`]: () => ({ json: { id: TODAY, status, now: '', done: 8 } }) },
  });
  await expect(page.getByText('The audio is still being recorded')).toBeVisible();
  status = 'done';
  world.today = today();
  await page.clock.runFor(16_000);
  await expect(slider(page)).toBeVisible();
});

test('a recording that will not load is explained, and the text still works', async ({ page, open }) => {
  const lost = () => ({ status: 500, json: { message: 'No' } });
  await open('/', { answers: { [`GET /api/editions/${TODAY}/audio.mp3`]: lost } });
  await page.getByRole('button', { name: play, exact: true }).click();
  await expect(page.getByRole('alert')).toHaveText(
    "The audio didn't load. Try again in a minute. The text is all here.",
  );
  await expect(page.getByRole('article')).toHaveCount(8);
});
