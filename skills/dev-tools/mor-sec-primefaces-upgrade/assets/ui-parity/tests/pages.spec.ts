/**
 * Sweep every view in pages.json: full-page screenshot, ARIA structure, focus order, health.
 * Journeys (interactive states) live in journeys.spec.ts.
 */
import * as fs from 'fs';
import * as path from 'path';
import { test, expect, gotoStable, focusOrder, expectHealthUnchanged } from './helpers';

type PageEntry = { name: string; path: string; waitFor?: string; mask?: string[]; focusOrder?: boolean };
const { pages } = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'pages.json'), 'utf8')) as { pages: PageEntry[] };

for (const p of pages) {
  test(`view ${p.name}`, async ({ page, health }) => {
    await gotoStable(page, p.path, p.waitFor);
    const mask = (p.mask ?? []).map((s) => page.locator(s));

    // Soft: one run reports every kind of difference instead of stopping at the first.
    await expect.soft(page, 'visual: whole view').toHaveScreenshot(`${p.name}.png`, { fullPage: true, mask });
    await expect.soft(page.locator('body'), 'structure: roles, names, states').toMatchAriaSnapshot({ name: `${p.name}.aria.yml` });
    if (p.focusOrder !== false) {
      expect.soft(await focusOrder(page), 'keyboard: tab order').toMatchSnapshot(`${p.name}.focus.txt`);
    }
    expectHealthUnchanged(health, p.name);
  });
}
