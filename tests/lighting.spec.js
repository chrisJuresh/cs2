// The page to try out where the sun stands (lighting.html)
import { test, expect } from './page.js';
const open = async (page, map = 'mirage') => { await page.goto('/lighting.html#' + map); await page.waitForFunction('loaded', null, {timeout:60_000}); };
const suns = page => page.evaluate('now()'), az = (page, i) => page.evaluate(i => scene._.st.panes.list[i].o.n.az, i);
test('three maps are drawn, each in its own light', async ({ page }) => {
  await open(page); await page.evaluate('go.on && document.querySelector("[data-play]").click()'); await page.waitForFunction('scene.info.idle', null, {timeout:60_000});
  await page.addStyleTag({content:'.rays,.dial,h2{visibility:hidden}'}); const shot = (await page.screenshot()).toString('base64');
  const seen = await page.evaluate(async b => { const i = new Image(); i.src = 'data:image/png;base64,' + b; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0);
    return ['t', 'ct', 'go'].map(s => { const r = document.querySelector(`[data-side=${s}] .map`).getBoundingClientRect(), d = g.getImageData(r.x, r.y, r.width, r.height).data; let n = 0, warm = 0; for (let k = 4; k < d.length; k += 4) { warm += d[k] - d[k + 2]; if (Math.abs(d[k] - d[k - 4]) > 12) n++; } return {detail:n / (d.length / 4), warm:warm / (d.length / 4)}; }); }, shot);
  for (const s of seen) expect(s.detail, 'share of the picture with detail in it').toBeGreaterThan(.02); expect(seen[0].warm).toBeGreaterThan(seen[1].warm + 10);
});
test('the other side follows, until you let it go', async ({ page }) => {
  await open(page); const dir = s => page.locator(`input[type=number][data-of=${s}][data-what=dir]`), up = s => page.locator(`input[type=number][data-of=${s}][data-what=up]`);
  await dir('t').fill('300'); await up('t').fill('50'); expect(await suns(page)).toMatchObject({t:[300, 50], ct:[120, 50]}); expect([await az(page, 0), await az(page, 1)]).toEqual([-120, 60]);
  await dir('ct').fill('80'); expect((await suns(page)).t).toEqual([260, 50]); await page.locator('[data-how=mirror]').click(); expect((await suns(page)).ct).toEqual([100, 50]);
  const link = page.locator('[data-link]'); await link.click(); await expect(link).toHaveAttribute('aria-checked', 'false'); await dir('ct').fill('10'); expect(await suns(page)).toMatchObject({t:[260, 50], ct:[10, 50]});
});
test('dragging a sun puts it where you let go, and only that map keeps it', async ({ page }) => {
  await open(page); const sun = page.locator('[data-side=t] .sun'), mid = async () => { const b = await sun.boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; }, [x, y] = await mid();
  await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + 24, y - 3, {steps:5}); await page.mouse.up(); const [u, v] = await mid(); expect(Math.hypot(u - x - 24, v - y + 3)).toBeLessThan(3);
  const chosen = await suns(page); await page.locator('[data-map=cache]').click(); await page.waitForFunction('loaded'); expect(await suns(page)).not.toEqual(chosen); await page.goto('about:blank'); await open(page); expect(await suns(page)).toEqual(chosen);
});
test('height lifts the sun up its dome, and a drag up the dome does the same', async ({ page }) => {
  await open(page); const sun = page.locator('[data-side=t] .sun'), mid = async () => { const b = await sun.boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; }, set = async (what, v) => page.locator(`input[type=number][data-of=t][data-what=${what}]`).fill(String(v));
  await set('dir', 169); let last = Infinity; for (const up of [10, 30, 55, 80]) { await set('up', up); const [, y] = await mid(); expect(y).toBeLessThan(last - 2); last = y; }
  for (const [dir, by, higher] of [[169, -20, true], [349, 4, false]]) { await set('dir', dir); await set('up', 30); const [x, y] = await mid(); await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x, y + by, {steps:5}); await page.mouse.up(); const [d, el] = (await suns(page)).t; expect(Math.abs(d - dir), 'the direction stays').toBeLessThan(5); higher ? expect(el).toBeGreaterThan(40) : expect(el).toBeLessThan(25); const [u, v] = await mid(); expect(Math.hypot(u - x, v - y - by)).toBeLessThan(3); }
});
test('the sun stays off the map, and arrows show its light only while it changes', async ({ page }) => {
  await open(page); for (const s of ['t', 'ct']) { const d = await page.locator(`[data-side=${s}] .dial`).boundingBox(), m = await page.locator(`[data-side=${s}] .map`).boundingBox(); expect(d.y).toBeGreaterThanOrEqual(m.y + m.height - 1); }
  const rays = page.locator('[data-side=t] .rays'); await expect(rays).toHaveCSS('opacity', '0'); await page.locator('input[type=number][data-of=ct][data-what=dir]').fill('72'); await expect(rays).toHaveClass(/on/); await expect(rays).toHaveCSS('opacity', '0');
});
test('the third map goes from the T sun to the CT sun, by the south or by the north', async ({ page }) => {
  await open(page); await page.locator('[data-set=site]').click(); const at = async v => { await page.locator('#at').fill(String(v)); return turn(180 - await az(page, 2)); }, turn = d => Math.round(((d % 360) + 360) % 360);
  expect(await at(0)).toBe(292); expect(await at(1000)).toBe(66); expect(await at(500)).toBe(179); await page.locator('[data-way=north]').click(); expect(await at(500)).toBe(359);
});
test('it plays by itself, and pauses', async ({ page }) => {
  await page.emulateMedia({reducedMotion:'no-preference'}); await open(page); const a = await page.evaluate('go.u'); await expect.poll(() => page.evaluate('go.u')).not.toBe(a); await page.locator('[data-play]').click(); const b = await page.evaluate('go.u'); await page.waitForTimeout(500); expect(await page.evaluate('go.u')).toBe(b);
});
for (const width of [360, 768, 1000, 1440]) test(`nothing sticks out at ${width} px`, async ({ page }) => {
  await page.setViewportSize({width, height:800}); await open(page, 'nuke'); expect(await page.evaluate('document.documentElement.scrollWidth')).toBeLessThanOrEqual(width);
  const out = await page.evaluate(() => [...document.querySelectorAll('.set *, footer *, #view *')].filter(e => e.checkVisibility()).filter(e => { const r = e.getBoundingClientRect(), p = e.closest('.set, footer, #view').getBoundingClientRect(); return r.left < p.left - 1 || r.right > p.right + 1; }).map(e => e.outerHTML.slice(0, 80))); expect(out).toEqual([]);
});
