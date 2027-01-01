// The short version, also run against the published site after each merge
import { test, expect, open, to, settled } from './page.js';
test('opens, draws the map and shows a lineup', async ({ page, browserName }) => {
  await open(page); await expect(page).toHaveTitle(/Opening Book/); await expect(page.locator('h1')).toHaveText('Mirage'); await expect(page.locator('.rank').first()).toBeVisible(); // it opens on the positions
  if (browserName === 'chromium') { await expect(page.locator('#flat')).toBeHidden(); await expect(page.locator('.mk').first()).toBeAttached(); } // the other engines may have no 3D on a machine without a graphics card
  await page.locator('[data-view=lineups]').click(); await page.locator('.row').first().click(); await expect(page).toHaveURL(/lineups\/[^/]+\/mirage-t-/); const pic = page.locator('#slab img').first(); await expect(pic).toBeVisible(); await expect.poll(() => pic.evaluate(e => e.naturalWidth)).toBeGreaterThan(0);
});
test('changes map', async ({ page }) => { await open(page); await page.locator('#tray').getByText('Nuke', {exact:true}).click(); await expect(page.locator('h1')).toHaveText('Nuke'); await settled(page); });
