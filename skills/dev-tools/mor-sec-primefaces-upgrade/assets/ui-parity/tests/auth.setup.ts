/**
 * Logs in once and saves the session for the other tests. Only runs when PARITY_AUTH=1.
 * Credentials come from the environment, never from this file.
 */
import { test as setup } from '@playwright/test';

setup('log in', async ({ page }) => {
  setup.skip(!process.env.PARITY_AUTH, 'PARITY_AUTH not set: the app needs no login');
  const user = process.env.PARITY_USER;
  const pass = process.env.PARITY_PASSWORD;
  if (!user || !pass) throw new Error('Set PARITY_USER and PARITY_PASSWORD');

  await page.goto(process.env.PARITY_LOGIN_PATH ?? 'login.xhtml');
  // TODO adapt to the app's login form (labels, ids, or j_security_check fields).
  await page.getByLabel(/user/i).fill(user);
  await page.getByLabel(/password/i).fill(pass);
  await page.getByRole('button', { name: /log ?in|sign ?in/i }).click();
  await page.waitForLoadState('networkidle');
  await page.context().storageState({ path: 'auth/state.json' });
});
