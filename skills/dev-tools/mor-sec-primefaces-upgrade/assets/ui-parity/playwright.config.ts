import { defineConfig, devices } from '@playwright/test';

const raw = process.env.PARITY_BASE_URL;
if (!raw) throw new Error('Set PARITY_BASE_URL, e.g. http://localhost:8080/myapp');
// Trailing slash so relative page paths keep the context root.
const baseURL = raw.endsWith('/') ? raw : `${raw}/`;

// One folder holds every baseline (screenshots, text and ARIA snapshots), so a single
// `git diff --stat <baseline-tag> -- ui-parity/tests/__baselines__` proves none were touched.
const baselines = '{testDir}/__baselines__/{testFilePath}/{arg}{ext}';

export default defineConfig({
  testDir: './tests',
  // Serial: the app's data is shared state, and parallel runs would reorder it between screenshots.
  fullyParallel: false,
  workers: 1,
  // No retries: a retry turns real flakiness into a silent pass.
  retries: 0,
  reporter: [['html', { open: 'never' }], ['list']],
  snapshotPathTemplate: baselines,
  expect: {
    timeout: 10_000,
    toHaveScreenshot: { maxDiffPixels: 0, animations: 'disabled', caret: 'hide', scale: 'css' },
    toMatchAriaSnapshot: { pathTemplate: baselines },
  },
  use: {
    baseURL,
    // Off by default: a setup trace records the typed password and the session cookie.
    // Only the test projects below turn it on, so a rewritten setup project stays untraced.
    trace: 'off',
    storageState: process.env.PARITY_AUTH ? 'auth/state.json' : undefined,
  },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    {
      name: 'desktop',
      dependencies: ['setup'],
      testIgnore: /auth\.setup\.ts/,
      use: {
        ...devices['Desktop Chrome'],
        trace: 'retain-on-failure',
        viewport: { width: 1366, height: 900 },
        deviceScaleFactor: 1,
        locale: 'en-US',
        timezoneId: 'UTC',
        colorScheme: 'light',
      },
    },
  ],
});
