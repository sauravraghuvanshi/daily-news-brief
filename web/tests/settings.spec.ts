import { profile } from './fixtures.ts';
import { expect, sent, test } from './helpers.ts';

const save = { name: 'Save changes' };

test('a change is saved with the whole profile', async ({ page, open }) => {
  const world = await open('/settings');
  await expect(page.getByRole('button', save)).toHaveCount(0);
  await page.getByLabel('Ready by').fill('06:45');
  await page.getByRole('checkbox', { name: 'Saturday' }).check();
  await page.getByRole('button', save).click();
  await expect(page.getByRole('button', save)).toHaveCount(0);
  const [sentProfile] = sent(world, 'PUT', '/api/profile') as ReturnType<typeof profile>[];
  const before = profile();
  expect(sentProfile).toEqual({
    ...before,
    schedule: { ...before.schedule, ready_by: '06:45', edition_days: ['mon', 'tue', 'wed', 'thu', 'fri', 'sat'] },
  });
  await page.reload();
  await expect(page.getByLabel('Ready by')).toHaveValue('06:45');
});

test('a mistake is explained in the words of the server, and nothing typed is lost', async ({ page, open }) => {
  const message = "There's a mistake in the profile. reader > first_name: '' should be non-empty";
  await open('/settings', { answers: { 'PUT /api/profile': () => ({ status: 422, json: { message } }) } });
  await page.getByLabel('First name').fill('');
  await page.getByLabel('Most alerts in a day').fill('5');
  await page.getByRole('button', save).click();
  await expect(page.getByRole('alert')).toHaveText(message);
  await expect(page.getByLabel('Most alerts in a day')).toHaveValue('5');
  await page.getByRole('button', { name: 'Undo them' }).click();
  await expect(page.getByLabel('First name')).toHaveValue('Asha');
});

test('the podcast link stays hidden until asked for, and a new one comes with a warning', async ({ page, open }) => {
  const world = await open('/settings');
  const podcast = page.getByRole('region', { name: 'Podcast' });
  await expect(podcast).toContainText('Anyone with this link can listen.');
  await expect(podcast).not.toContainText('/podcast/');
  await podcast.getByRole('button', { name: 'Show the link' }).click();
  await expect(podcast).toContainText('https://brief.example/podcast/made-up-secret-for-tests/feed.xml');
  await podcast.getByRole('button', { name: 'Create a new link' }).click();
  await expect(podcast).toContainText('The old link stops working at once.');
  expect(sent(world, 'POST', '/api/podcast/new-link')).toEqual([]);
  await podcast.getByRole('button', { name: 'Create it' }).click();
  await expect(podcast).toContainText('second-made-up-secret-for-tests');
});

test('the brief-ready alert is off until the reader turns it on', async ({ page, open }) => {
  const world = await open('/settings');
  const ready = page.getByRole('checkbox', { name: 'Tell me when the brief is ready' });
  await expect(ready).not.toBeChecked();
  await ready.check();
  await page.getByRole('checkbox', { name: 'Alert me about Example Models' }).check();
  await page.getByLabel('Watch another service').selectOption('Example Packages');
  await page.getByRole('button', save).click();
  await expect(page.getByRole('button', save)).toHaveCount(0);
  const [saved] = sent(world, 'PUT', '/api/profile') as ReturnType<typeof profile>[];
  expect(saved?.alerts.brief_ready).toBe(true);
  expect(saved?.services.map((s) => [s.name, s.alert])).toEqual([
    ['Example Git', true],
    ['Example Cloud', true],
    ['ExampleLab', true],
    ['Example Models', true],
    ['Example Mail', false],
    ['Example Packages', true],
  ]);
  expect(saved?.services[0]?.parts, 'a choice made elsewhere is kept').toEqual(['Builds']);
});

test('a test alert reports what happened, and a device can be turned off', async ({ page, open }) => {
  const world = await open('/settings');
  const alerts = page.getByRole('region', { name: 'Alerts' });
  await alerts.getByRole('button', { name: 'Send a test alert' }).click();
  await expect(alerts.getByText('Sent. It should arrive in a few seconds.')).toBeVisible();
  await alerts.getByRole('button', { name: 'Turn off alerts on Chrome on Android' }).click();
  await expect(alerts.getByText('Chrome on Android')).toHaveCount(0);
  expect(world.calls.some((call) => call.method === 'DELETE' && call.path === '/api/devices/d1')).toBe(true);
});

test('turning on alerts asks again when the browser refuses, then says plainly what to do', async ({ page, open }) => {
  // Test browsers have no alert service. This stands in for one that refuses `refusals` times.
  await page.addInitScript(() => {
    const state = Object.assign(window, { refusals: 5 });
    const pushManager = {
      getSubscription: () => Promise.resolve(null),
      subscribe: () =>
        state.refusals-- > 0
          ? Promise.reject(new DOMException('Registration failed - push service error', 'AbortError'))
          : Promise.resolve({ toJSON: () => ({ endpoint: 'https://push.example/1' }) }),
    };
    ServiceWorkerContainer.prototype.getRegistration = () =>
      Promise.resolve({ pushManager } as unknown as ServiceWorkerRegistration);
    Object.defineProperty(Notification, 'permission', { value: 'granted' });
    Notification.requestPermission = () => Promise.resolve('granted');
  });
  const world = await open('/settings');
  const alerts = page.getByRole('region', { name: 'Alerts' });
  await alerts.getByRole('button', { name: 'Turn on alerts on this device' }).click();
  await expect(alerts.getByRole('alert')).toContainText('Restart the browser and try again');
  expect(sent(world, 'POST', '/api/devices')).toEqual([]);

  // Three of the five refusals are used up, so the third try gets through.
  await alerts.getByRole('button', { name: 'Turn on alerts on this device' }).click();
  await expect.poll(() => sent(world, 'POST', '/api/devices')).toHaveLength(1);
  await expect(alerts.getByRole('alert')).toHaveCount(0);
});

test('an iPhone in the browser is shown how to add the app first', async ({ page, open }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'userAgent', {
      value: 'Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) Safari/605.1',
    });
  });
  await open('/settings');
  const alerts = page.getByRole('region', { name: 'Alerts' });
  await expect(alerts).toContainText('On an iPhone or iPad, alerts work only from the Home Screen.');
  await expect(alerts).toContainText('Choose Add to Home Screen');
  await expect(alerts.getByRole('button', { name: 'Turn on alerts on this device' })).toHaveCount(0);
});

test('people who can read are added and removed by email', async ({ page, open }) => {
  const world = await open('/settings');
  const people = page.getByRole('region', { name: 'People who can read it' });
  await people.getByLabel('Add someone').fill('meera@example.com');
  await people.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(people.getByText('meera@example.com')).toBeVisible();
  await people.getByRole('button', { name: 'Remove ravi@example.com' }).click();
  await expect(people.getByText('ravi@example.com')).toHaveCount(0);
  expect(sent(world, 'PUT', '/api/readers')).toEqual([
    { emails: ['ravi@example.com', 'meera@example.com'] },
    { emails: ['meera@example.com'] },
  ]);
});

test('a profile can be taken out and brought in', async ({ page, open }) => {
  const world = await open('/settings');
  const file = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download my profile' }).click();
  expect((await file).suggestedFilename()).toBe('profile.yaml');
  await page
    .getByLabel('Choose a file')
    .setInputFiles({ name: 'profile.yaml', mimeType: 'text/yaml', buffer: Buffer.from('version: 1\n') });
  await expect(page.getByLabel('Or paste its text')).toHaveValue('version: 1\n');
  await page.getByRole('button', { name: 'Use this profile' }).click();
  await expect(page.getByRole('main').getByText('Your profile is in place')).toBeVisible();
  expect(sent(world, 'POST', '/api/profile/file')).toEqual([{ text: 'version: 1\n' }]);
});

test('deleting everything needs the exact words', async ({ page, open }) => {
  const world = await open('/settings');
  const button = page.getByRole('button', { name: 'Delete everything' });
  await expect(button).toBeDisabled();
  await page.getByLabel('Type “delete everything” to confirm').fill('delete');
  await expect(button).toBeDisabled();
  await page.getByLabel('Type “delete everything” to confirm').fill('delete everything');
  await button.click();
  await expect(page).toHaveURL('/');
  expect(world.calls.filter((call) => call.method === 'DELETE').map((call) => call.path)).toEqual([
    '/api/data?confirm=delete%20everything',
  ]);
});
