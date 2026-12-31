// Contrast, names for screen readers, widths, and opening the page straight from disk
import path from 'node:path'; import { pathToFileURL } from 'node:url'; import { test, expect, open, to, settled, flatOnly } from './page.js';
const contrast = page => page.evaluate(() => {
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently:true}), rgb = c => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data]; };
  const lum = c => { const f = c.slice(0, 3).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const back = e => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c[3] > 250) return c; } return rgb(getComputedStyle(document.documentElement).backgroundColor); };
  const low = {}; for (const e of document.querySelectorAll('body *')) {
    if (!e.offsetParent || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(e), g = back(e), c = rgb(s.color), a = c[3] / 255, x = lum(c.map((v, i) => v * a + g[i] * (1 - a))), y = lum(g), r = (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
    if (r < (parseFloat(s.fontSize) >= 24 ? 3 : 4.5)) low[e.className || e.tagName] = +r.toFixed(2);
  } return low;
});
for (const theme of ['dark', 'light']) test(`text is readable in ${theme}`, async ({ page }) => {
  await flatOnly(page); await page.addInitScript(t => localStorage.setItem('theme', t), theme); await open(page); await page.addStyleTag({content:'*{transition:none!important;animation:none!important}'});
  const lineup = await page.evaluate(() => lineups().find(l => l.side === 'ct').id);
  for (const h of ['mirage/t', 'mirage/ct/lineups/all/' + lineup, 'mirage/ct/positions/1']) { await to(page, h); await page.waitForTimeout(400); expect(await contrast(page), h).toEqual({}); }
});
test('every control has a name', async ({ page }) => {
  await flatOnly(page); await open(page, 'nuke/t');
  expect(await page.evaluate(() => [...document.querySelectorAll('button,input,a')].filter(e => e.offsetParent && !(e.getAttribute('aria-label') || e.innerText || '').trim()).map(e => e.outerHTML.slice(0, 90)))).toEqual([]);
});
test('nothing runs off the side at any width', async ({ page }) => {
  await flatOnly(page); await open(page, 'nuke/ct');
  for (const width of [320, 360, 390, 768, 1000, 1280, 1920]) { await page.setViewportSize({width, height:800}); await page.waitForTimeout(150);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), width + ' px').toBeLessThanOrEqual(0);
    const box = await page.locator('#sides').boundingBox(); expect(box.x + box.width, 'side switch at ' + width).toBeLessThanOrEqual(width); }
});
test('opens from disk without a server', async ({ page }) => {
  await page.goto(pathToFileURL(path.resolve(import.meta.dirname, '../index.html')).href + '#mirage/t'); await settled(page); await expect(page.locator('#flat')).toBeHidden(); await expect(page.locator('.mk').first()).toBeAttached();
});
