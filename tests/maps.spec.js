// Every model loads and is really drawn
import { test, expect, MAPS, open } from './page.js';
for (const map of MAPS) test(`${map} in 3D`, async ({ page }) => {
  await open(page, map + '/t'); await expect(page.locator('#flat')).toBeHidden(); await expect(page.locator('#scene')).toBeVisible(); await expect(page.locator('.mk').first()).toBeAttached(); await page.waitForTimeout(500);
  await page.addStyleTag({content:'#labels,#tools,#still,.top,.tray{visibility:hidden!important}'}); // the model alone
  const shot = await page.screenshot({clip:{x:60, y:80, width:page.viewportSize().width * .55, height:page.viewportSize().height * .7}});
  const share = await page.evaluate(async b => { // pixels that differ sharply from their neighbour: a soft empty backdrop has none
    const i = new Image(); i.src = 'data:image/png;base64,' + b; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let n = 0;
    for (let k = 4; k < d.length; k += 4) if (Math.abs(d[k] - d[k - 4]) > 12) n++; return n / (d.length / 4); }, shot.toString('base64'));
  expect(share, 'share of the picture with detail in it').toBeGreaterThan(.02);
});
