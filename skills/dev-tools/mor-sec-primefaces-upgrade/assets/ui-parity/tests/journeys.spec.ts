/**
 * Journeys: the interactive states a page sweep cannot see. Write one per component type the
 * inventory found (see "Checklist of journeys by component" in references/ui-parity.md).
 * Each journey asserts BEHAVIOUR (data, counts, messages) and screenshots each visual state.
 *
 * The examples below show the patterns; replace the TODO ids, labels and paths with the app's own,
 * and delete examples for components the app does not use.
 */
import { test, expect, byId, gotoStable, waitForPrimeFacesIdle, expectHealthUnchanged } from './helpers';
import { chooseFromMenu, openMenu, openDatePopup, sortBy, rowCount } from './pf';

test.describe('TODO view name', () => {
  test.beforeEach(async ({ page }) => {
    await gotoStable(page, 'TODO/path.xhtml');
  });

  test('data table: sort, filter, page', async ({ page, health }) => {
    const table = 'TODO:form:table';
    const total = await rowCount(page, table);

    await sortBy(page, table, 'TODO column header');
    await expect(byId(page, table)).toHaveScreenshot('table-sorted-asc.png');
    await sortBy(page, table, 'TODO column header');
    await expect(byId(page, table)).toHaveScreenshot('table-sorted-desc.png');

    await byId(page, `${table}:TODO_column_id:filter`).fill('TODO filter text');
    await waitForPrimeFacesIdle(page);
    expect(await rowCount(page, table)).toBeLessThanOrEqual(total);
    await expect(byId(page, table)).toHaveScreenshot('table-filtered.png');

    await byId(page, table).getByRole('button', { name: /next/i }).first().click();
    await waitForPrimeFacesIdle(page);
    await expect(page).toHaveScreenshot('table-page-2.png', { fullPage: true }); // full page: catches paginator position
    expectHealthUnchanged(health, 'journey-table');
  });

  test('dialog: open, render, close with Escape', async ({ page, health }) => {
    await page.getByRole('button', { name: 'TODO open-dialog button' }).click();
    const dlg = byId(page, 'TODO:dialogId');
    await expect(dlg).toBeVisible();
    await waitForPrimeFacesIdle(page);
    await expect(page).toHaveScreenshot('dialog-open.png'); // viewport: modal overlay + position
    await page.keyboard.press('Escape');
    await expect(dlg).toBeHidden();
    expectHealthUnchanged(health, 'journey-dialog');
  });

  test('form: empty submit shows the same validation', async ({ page, health }) => {
    await page.getByRole('button', { name: 'TODO save button' }).click();
    await waitForPrimeFacesIdle(page);
    await expect(page.getByText('TODO required message text').first()).toBeVisible();
    await expect(page).toHaveScreenshot('form-validation.png', { fullPage: true });
    expectHealthUnchanged(health, 'journey-validation');
  });

  test('select one menu: panel and choice', async ({ page, health }) => {
    const menu = 'TODO:form:menu';
    await openMenu(page, menu);
    await expect(page).toHaveScreenshot('menu-open.png');
    await page.keyboard.press('Escape');
    await chooseFromMenu(page, menu, 'TODO option label');
    await expect(byId(page, `${menu}_label`)).toHaveText('TODO option label');
    expectHealthUnchanged(health, 'journey-menu');
  });

  test('date input: popup and format', async ({ page, health }) => {
    const cal = 'TODO:form:date';
    await openDatePopup(page, cal);
    await expect(page).toHaveScreenshot('date-popup.png');
    await page.keyboard.press('Escape');
    await byId(page, `${cal}_input`).fill('TODO date in the ORIGINAL app format');
    await page.getByRole('button', { name: 'TODO save button' }).click();
    await waitForPrimeFacesIdle(page);
    // Behaviour: the value round-trips in the same format (defaults changed across versions).
    await expect(byId(page, `${cal}_input`)).toHaveValue('TODO expected formatted value');
    expectHealthUnchanged(health, 'journey-date');
  });
});
