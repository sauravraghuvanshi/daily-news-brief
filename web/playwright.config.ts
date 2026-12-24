import { defineConfig } from '@playwright/test';

const onCi = Boolean(process.env.CI);

export default defineConfig({
  testDir: 'tests',
  testMatch: '*.spec.ts',
  fullyParallel: true,
  forbidOnly: onCi,
  retries: onCi ? 1 : 0,
  workers: onCi ? undefined : 4,
  reporter: onCi ? [['list'], ['github']] : 'list',
  // Several new browsers at once can take a while to start. A passing test never waits this long.
  expect: { timeout: 30_000 },
  timeout: 120_000,
  use: {
    baseURL: 'http://localhost:4173',
    // A laptop uses the Edge that's already there. CI installs Chromium.
    channel: onCi ? undefined : 'msedge',
    locale: 'en-IN',
    timezoneId: 'Asia/Kolkata',
    serviceWorkers: 'block',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'phone', use: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true } },
    { name: 'laptop', use: { viewport: { width: 1280, height: 800 } } },
  ],
  webServer: {
    command: 'npx vite build --logLevel warn && npx vite preview',
    url: 'http://localhost:4173',
    reuseExistingServer: !onCi,
  },
});
