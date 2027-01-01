// Contrast, names for screen readers, widths, and opening the page straight from disk
import path from 'node:path'; import { pathToFileURL } from 'node:url'; import { test, expect, open, to, settled, flatOnly } from './page.js';
// The page is lit by a gradient, so each text is held against the pixels really behind it: a picture of the page with the text hidden.
async function contrast(page) {
  const hide = await page.addStyleTag({content:'body *{color:transparent!important}'}), shot = (await page.screenshot()).toString('base64'); await hide.evaluate(e => e.remove());
  return page.evaluate(async b64 => {
    const i = new Image(); i.src = 'data:image/png;base64,' + b64; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const px = c.getContext('2d', {willReadFrequently:true}); px.drawImage(i, 0, 0); const k = i.width / innerWidth;
    const cv = document.createElement('canvas').getContext('2d', {willReadFrequently:true}), rgb = c => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data]; };
    const lum = c => { const f = c.slice(0, 3).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
    const foot = document.querySelector('.foot'), under = getComputedStyle(foot).position === 'sticky' ? foot.getBoundingClientRect().top : Infinity; // the list scrolls away behind the links at its end
    const low = {}; let n = 0; for (const e of document.querySelectorAll('body *')) {
      if (!e.offsetParent || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
      const box = getComputedStyle(document.querySelector('.info') ?? e).overflowY === 'auto' && e.closest('.info')?.getBoundingClientRect(); // a list that scrolls by itself: only what shows, above its fading edge
      const s = getComputedStyle(e), c = rgb(s.color), a = c[3] / 255; let worst = 99;
      const lines = [...e.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()).flatMap(n => { const t = document.createRange(); t.selectNodeContents(n); return [...t.getClientRects()]; }).filter(r => r.width > 1); // its own words, not a badge beside them or its own border
      for (const r of lines) for (const u of [.05, .35, .65, .95]) for (const v of [.2, .8]) { const x = r.left + r.width * u, y = r.top + r.height * v; if (box && (y < box.top || y > box.bottom - 24) || x < 0 || y < 0 || x >= innerWidth || y >= innerHeight || y > under && e.closest('.slab') && !foot.contains(e)) continue;
        const g = [...px.getImageData(x * k, y * k, 1, 1).data], p = lum(c.map((v, i) => v * a + g[i] * (1 - a))), q = lum(g); worst = Math.min(worst, (Math.max(p, q) + .05) / (Math.min(p, q) + .05)); }
      if (worst < 99) n++; if (worst < (parseFloat(s.fontSize) >= 24 ? 3 : 4.5)) low[`${e.className || e.tagName} ${e.textContent.trim().slice(0, 20)}`] = +worst.toFixed(2);
    } return n > 20 ? low : {texts:n}; }, shot);
}
const calm = page => page.addStyleTag({content:'*,*::before,*::after{transition:none!important;animation:none!important}'});
for (const side of ['ct', 't']) for (const mode of ['dark', 'light']) test(`text is readable in ${side} ${mode}`, async ({ page }) => {
  await flatOnly(page); await page.addInitScript(t => localStorage.setItem('theme', t), mode); await open(page, 'mirage/' + side); await calm(page);
  const lineup = await page.evaluate(side => lineups().find(l => l.side === side).id, side);
  for (const h of [`mirage/${side}`, `mirage/${side}/lineups/all`, `mirage/${side}/lineups/all/${lineup}`, `mirage/${side}/positions/1`]) { await to(page, h); for (const y of [0, 700]) { await page.evaluate(y => { for (const e of document.querySelectorAll('#slab, .info')) e.scrollTo(0, y); }, y); await page.waitForTimeout(250); expect(await contrast(page), `${h} at ${y}`).toEqual({}); } }
});
test('the side sets the light, and dark or light stays as you chose', async ({ page }) => {
  await flatOnly(page); await open(page, 'mirage/t'); await calm(page); const look = () => page.evaluate(() => [document.documentElement.dataset.sun, document.documentElement.dataset.theme, getComputedStyle(document.body).backgroundColor === getComputedStyle(Object.assign(document.body.appendChild(document.createElement('i')), {style:`color:${document.querySelector('meta[name=theme-color]').content}`})).color]);
  expect(await look()).toEqual(['t', 'dark', true]); await page.click('#sides [data-side=ct]'); expect(await look()).toEqual(['ct', 'dark', true]);
  await page.click('[data-theme-to]'); expect(await look()).toEqual(['ct', 'light', true]); await page.goBack(); await expect.poll(look).toEqual(['t', 'light', true]);
  await page.reload(); await settled(page); await calm(page); expect(await look()).toEqual(['t', 'light', true]);
});
test('every control has a name', async ({ page }) => {
  await flatOnly(page); await open(page, 'nuke/t');
  for (const view of ['positions', 'lineups']) { await to(page, `nuke/t/${view}/all`); expect(await page.evaluate(() => [...document.querySelectorAll('button,input,a')].filter(e => e.offsetParent && !(e.getAttribute('aria-label') || e.innerText || '').trim()).map(e => e.outerHTML.slice(0, 90))), view).toEqual([]); }
});
test('nothing runs off the side at any width', async ({ page }) => {
  await flatOnly(page); await open(page, 'nuke/ct');
  for (const view of ['positions', 'lineups']) for (const width of [320, 360, 390, 768, 1000, 1280, 1920]) { await to(page, `nuke/ct/${view}/all`); await page.setViewportSize({width, height:800}); await page.waitForTimeout(150);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), width + ' px').toBeLessThanOrEqual(0);
    const box = await page.locator('#sides').boundingBox(); expect(box.x + box.width, 'side switch at ' + width).toBeLessThanOrEqual(width); }
});
test('opens from disk without a server', async ({ page }) => {
  await page.goto(pathToFileURL(path.resolve(import.meta.dirname, '../index.html')).href + '#mirage/t'); await settled(page); await expect(page.locator('#flat')).toBeHidden(); await expect(page.locator('.mk').first()).toBeAttached();
});
