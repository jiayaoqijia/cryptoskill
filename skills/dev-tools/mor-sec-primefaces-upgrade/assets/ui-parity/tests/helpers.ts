import { test as base, expect, Page, Locator } from '@playwright/test';

/** Locate a JSF component by client id. Attribute form, because ':' breaks CSS #id selectors. */
export const byId = (page: Page, clientId: string): Locator => page.locator(`[id="${clientId}"]`);

/** Strip run-specific noise so health and focus snapshots compare across runs and versions. */
export function normalize(s: string, origin: string): string {
  return s
    .split(origin).join('')
    .replace(/;jsessionid=[^?#\s'"]*/gi, '')
    .replace(/\?[^\s'"]*/g, '')
    .replace(/:\d+:\d+/g, '')
    .replace(/j_idt\d+/g, 'j_idt#')
    .trim();
}

/**
 * Wait until PrimeFaces has no AJAX in flight. These globals exist from PrimeFaces 3 through 16,
 * so the same wait works before and after the upgrade. Re-check before phase 5 (PF 17).
 */
export async function waitForPrimeFacesIdle(page: Page, timeout = 15_000): Promise<void> {
  await page.waitForFunction(() => {
    const w = window as any;
    if (document.readyState !== 'complete') return false;
    if (w.jQuery && w.jQuery.active > 0) return false;
    const q = w.PrimeFaces?.ajax?.Queue;
    if (q && typeof q.isEmpty === 'function' && !q.isEmpty()) return false;
    return true;
  }, undefined, { timeout });
  await page.evaluate(async () => {
    await (document as any).fonts?.ready;
    await Promise.all(
      Array.from(document.images)
        .filter((img) => !img.complete)
        .map((img) => new Promise((r) => { img.onload = img.onerror = r; })),
    );
  });
}

/** Navigate and wait until the view is fully rendered and idle. */
export async function gotoStable(page: Page, path: string, waitFor?: string): Promise<void> {
  await page.goto(path);
  await waitForPrimeFacesIdle(page);
  if (waitFor) await page.locator(waitFor).first().waitFor();
}

/** Tab through the page and record which element receives focus; catches tab-order regressions. */
export async function focusOrder(page: Page, max = 40): Promise<string> {
  const origin = new URL(page.url()).origin;
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  const seen: string[] = [];
  for (let i = 0; i < max; i++) {
    await page.keyboard.press('Tab');
    const label = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el || el === document.body) return 'body';
      const name = el.getAttribute('aria-label') || el.getAttribute('name') || (el.textContent || '').trim().slice(0, 40);
      return `${el.tagName.toLowerCase()}#${el.id || '-'} ${name}`;
    });
    const n = normalize(label, origin);
    if (seen.length && n === seen[0]) break; // wrapped around
    seen.push(n);
  }
  // Leave focus where a user would not, so later screenshots have no focus ring.
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  return seen.join('\n') + '\n';
}

type Fixtures = { health: string[] };

/**
 * `test` with an auto fixture that:
 *  - turns off jQuery animations (PrimeFaces animates overlays with jQuery, which CSS `animations: 'disabled'` misses);
 *  - records console errors, page errors, failed requests and HTTP >= 400 for the health snapshot.
 */
export const test = base.extend<Fixtures>({
  health: [async ({ page, baseURL }, use) => {
    await page.addInitScript(() => {
      const off = () => { const j = (window as any).jQuery; if (j?.fx) j.fx.off = true; };
      document.addEventListener('DOMContentLoaded', off);
      window.addEventListener('load', off);
    });
    const origin = new URL(baseURL!).origin;
    const issues: string[] = [];
    page.on('console', (m) => { if (m.type() === 'error') issues.push(`console: ${normalize(m.text(), origin)}`); });
    page.on('pageerror', (e) => issues.push(`pageerror: ${normalize(e.message, origin)}`));
    page.on('requestfailed', (r) => issues.push(`requestfailed: ${normalize(r.url(), origin)} ${r.failure()?.errorText ?? ''}`.trim()));
    page.on('response', (r) => { if (r.status() >= 400) issues.push(`http ${r.status()}: ${normalize(r.url(), origin)}`); });
    await use(issues);
  }, { auto: true }],
});

/**
 * Compare the health issues against the baseline. The baseline run records the errors the
 * original app already had, so only NEW errors fail.
 */
export function expectHealthUnchanged(health: string[], name: string): void {
  const text = [...new Set(health)].sort().join('\n') + '\n';
  expect.soft(text, 'new console errors, page errors or failed requests').toMatchSnapshot(`${name}.health.txt`);
}

export { expect };
