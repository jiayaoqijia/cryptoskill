/**
 * The only place that knows PrimeFaces widget DOM conventions. When an upgrade changes widget
 * markup and a journey fails only because of a selector here, fix it here, never in the baselines.
 * Conventions used (stable from PF 3 through 16): `<clientId>_panel`, `<clientId>_input`.
 */
import { Page } from '@playwright/test';
import { byId, waitForPrimeFacesIdle } from './helpers';

/** p:selectOneMenu / p:selectCheckboxMenu: open the panel. */
export async function openMenu(page: Page, clientId: string) {
  await byId(page, clientId).click();
  await byId(page, `${clientId}_panel`).waitFor({ state: 'visible' });
}

/** p:selectOneMenu: choose an option by its visible label. */
export async function chooseFromMenu(page: Page, clientId: string, label: string) {
  await openMenu(page, clientId);
  await byId(page, `${clientId}_panel`).getByText(label, { exact: true }).click();
  await waitForPrimeFacesIdle(page);
}

/** p:calendar / p:datePicker: open the popup by focusing the input. */
export async function openDatePopup(page: Page, clientId: string) {
  await byId(page, `${clientId}_input`).click();
  await waitForPrimeFacesIdle(page);
}

/** p:autoComplete: type and wait for suggestions. */
export async function typeAutoComplete(page: Page, clientId: string, text: string) {
  await byId(page, `${clientId}_input`).pressSequentially(text, { delay: 50 });
  await byId(page, `${clientId}_panel`).waitFor({ state: 'visible' });
  await waitForPrimeFacesIdle(page);
}

/** p:dataTable: click a column header to sort, by the header's visible text. */
export async function sortBy(page: Page, tableId: string, header: string) {
  await byId(page, tableId).getByRole('columnheader', { name: header }).click();
  await waitForPrimeFacesIdle(page);
}

/** p:dataTable: count data rows (excludes the empty-message row). */
export async function rowCount(page: Page, tableId: string): Promise<number> {
  return byId(page, `${tableId}_data`).locator('tr[data-ri]').count();
}
