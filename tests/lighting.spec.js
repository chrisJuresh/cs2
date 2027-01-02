// The page to try out where the sun stands (lighting.html)
import { test, expect } from './page.js';
const open = async (page, map = 'mirage') => { await page.goto('/lighting.html#' + map); await page.waitForFunction('loaded', null, {timeout:60_000}); };
const suns = page => page.evaluate('now()'), sun = (page, i) => page.evaluate(i => { const {az, el} = scene._.st.panes.list[i].o.n; return {az, el}; }, i), slide = (page, s, what, v) => page.locator(`[data-of=${s}][data-what=${what}]`).fill(String(v));
test('three maps are drawn, each in its own light', async ({ page }) => {
  await open(page); await page.evaluate('go.on && document.querySelector("[data-play]").click()'); await page.waitForFunction('scene.info.idle', null, {timeout:60_000});
  await page.addStyleTag({content:'.dial,h2{visibility:hidden}'}); const shot = (await page.screenshot()).toString('base64');
  const seen = await page.evaluate(async b => { const i = new Image(); i.src = 'data:image/png;base64,' + b; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0);
    return ['t', 'ct', 'go'].map(s => { const r = document.querySelector(`[data-side=${s}] .map`).getBoundingClientRect(), d = g.getImageData(r.x, r.y, r.width, r.height).data; let n = 0, warm = 0; for (let k = 4; k < d.length; k += 4) { warm += d[k] - d[k + 2]; if (Math.abs(d[k] - d[k - 4]) > 12) n++; } return {detail:n / (d.length / 4), warm:warm / (d.length / 4)}; }); }, shot);
  for (const s of seen) expect(s.detail, 'share of the picture with detail in it').toBeGreaterThan(.02); expect(seen[0].warm).toBeGreaterThan(seen[1].warm + 10);
});
test('the sun stands where the real one does at that time', async ({ page }) => {
  await open(page); // against the textbook formulas for a day in spring: a place at 90 - top degrees from the equator, sun over the equator
  const off = await page.evaluate(() => { let most = 0; for (const top of [35, 55, 80]) for (let time = 6.5; time <= 17.5; time += .5) { const lat = (90 - top) * RAD, h = (time - 12) * 15 * RAD, el = Math.asin(Math.cos(lat) * Math.cos(h)), south = Math.atan2(Math.sin(h), Math.cos(h) * Math.sin(lat)), s = sunAt({time, turn:0, top}); most = Math.max(most, Math.abs(s.el - el / RAD), Math.abs(s.az + south / RAD)); } return most; });
  expect(off).toBeLessThan(1e-6); const at = (time, turn) => page.evaluate(v => sunAt(v), {time, turn, top:50}); expect((await at(12, 0)).el).toBeCloseTo(50); expect((await at(18, 0)).el).toBeCloseTo(0); expect((await at(6, 0)).az).toBeCloseTo(90); expect((await at(18, 0)).az).toBeCloseTo(-90); expect((await at(12, 90)).az).toBeCloseTo(-90);
});
test('lower sunlight is redder', async ({ page }) => {
  await open(page); const [low, high] = await page.evaluate(() => [12, 60].map(el => { const k = sunlit(LOOK('ct'), {az:0, el}).key; return parseInt(k.slice(5), 16) / parseInt(k.slice(1, 3), 16); })); expect(low).toBeLessThan(high - .2); expect(await page.evaluate("sunlit(LOOK('t'), {az:0, el:LOOK('t').sun[1]}).key")).toBe(await page.evaluate("LOOK('t').key"));
});
test('the other side is as far from noon, until you let it go', async ({ page }) => {
  await open(page); await slide(page, 't', 'top', 60); await slide(page, 't', 'turn', 40); await slide(page, 't', 'time', await page.locator('[data-of=t][data-what=time]').getAttribute('max')); let n = await suns(page); expect(n.t.time + n.ct.time).toBeCloseTo(24); expect(n.ct).toMatchObject({turn:40, top:60}); expect((await sun(page, 0)).el).toBeCloseTo(10, 0); expect((await sun(page, 1)).el).toBeCloseTo((await sun(page, 0)).el);
  await slide(page, 'ct', 'turn', 100); expect((await suns(page)).t.turn).toBe(100); const link = page.locator('[data-link]'); await link.click(); await expect(link).toHaveAttribute('aria-checked', 'false'); await slide(page, 'ct', 'turn', 10); n = await suns(page); expect([n.t.turn, n.ct.turn]).toEqual([100, 10]);
});
test('on the small sky the sun goes along its path and the ring turns it, and only that map keeps it', async ({ page }) => { test.setTimeout(180_000); // three models, slow without a graphics card
  await open(page, 'dust2'); const first = await suns(page), box = await page.locator('[data-side=t] .dial').boundingBox(), drag = async (a, b) => { await page.mouse.move(box.x + a.x, box.y + a.y); await page.mouse.down(); await page.mouse.move(box.x + b.x, box.y + b.y, {steps:8}); await page.mouse.up(); };
  const where = time => page.evaluate(time => stand(dome(sides.t), {...now().t, time}), time); await drag(await where(first.t.time), await where(13.5)); let n = await suns(page); expect(Math.abs(n.t.time - 13.5)).toBeLessThan(.25); expect(n.t.turn).toBe(first.t.turn); expect(n.ct.time).toBeCloseTo(24 - n.t.time);
  const ring = a => page.evaluate(a => spot(dome(sides.t), a + view.az, 0), a), free = Math.sin(((await sun(page, 0)).az - await page.evaluate('view.az')) * Math.PI / 180) > 0 ? -60 : 60; await drag(await ring(free), await ring(free + 30)); const m = await suns(page); expect(Math.abs(((first.t.turn - m.t.turn) % 360 + 360) % 360 - 30)).toBeLessThan(2); expect(m.t.time).toBe(n.t.time);
  await page.locator('[data-map=cache]').click(); await page.waitForFunction('loaded'); expect(await suns(page)).not.toEqual(m); await page.goto('about:blank'); await open(page, 'dust2'); expect(await suns(page)).toEqual(m);
});
test('the third map goes along the path from T to CT, by way of noon', async ({ page }) => {
  await open(page); await slide(page, 't', 'time', 16); const at = async v => { await page.locator('#at').fill(String(v)); return sun(page, 2); }; expect((await at(0)).el).toBeCloseTo((await sun(page, 0)).el); expect((await at(1000)).az).toBeCloseTo((await sun(page, 1)).az); expect((await at(500)).el).toBeCloseTo((await suns(page)).t.top); await expect(page.locator('#clock')).toHaveText('12:00');
});
test('the suns of the site can be put back', async ({ page }) => {
  await open(page); await page.locator('[data-set=site]').click(); for (const [i, s] of ['t', 'ct'].entries()) { const {az, el} = await sun(page, i), [a, e] = await page.evaluate(s => lookFor('mirage', s, 'dark').sun, s); expect(Math.cos((az - a) * Math.PI / 180)).toBeCloseTo(1, 4); expect(el).toBeCloseTo(e, 1); }
});
test('it plays by itself, and pauses', async ({ page }) => {
  await page.emulateMedia({reducedMotion:'no-preference'}); await open(page); const a = await page.evaluate('go.u'); await expect.poll(() => page.evaluate('go.u'), {timeout:60_000}).not.toBe(a); await page.locator('[data-play]').click(); const b = await page.evaluate('go.u'); await page.waitForTimeout(500); expect(await page.evaluate('go.u')).toBe(b);
});
for (const width of [360, 768, 1000, 1440]) test(`nothing sticks out at ${width} px`, async ({ page }) => {
  await page.setViewportSize({width, height:800}); await open(page, 'nuke'); expect(await page.evaluate('document.documentElement.scrollWidth')).toBeLessThanOrEqual(width);
  const out = await page.evaluate(() => [...document.querySelectorAll('.set *, footer *, #view *')].filter(e => e.checkVisibility()).filter(e => { const r = e.getBoundingClientRect(), p = e.closest('.set, footer, #view').getBoundingClientRect(); return r.left < p.left - 1 || r.right > p.right + 1; }).map(e => e.outerHTML.slice(0, 80))); expect(out).toEqual([]);
});
