// Fingers on the map, sent to the browser as real touches: what you touch has to stay under your finger
import { test, expect, open } from './page.js';
test.skip(({ hasTouch, browserName }) => !hasTouch || browserName !== 'chromium', 'needs a touchscreen');
test.use({deviceScaleFactor:1}); // fewer pixels to draw; fingers don't care

async function hand(page, map = '#scene') {
  const cdp = await page.context().newCDPSession(page), where = () => page.locator(map).boundingBox(); let box = await where(); // the page can scroll, so look() again before a gesture
  // A touchscreen stamps every touch with its own time, however slowly the page draws. So does this: 16 ms apart, plus the rests asked for.
  let t = Date.now() / 1000; const rest = ms => { t += ms / 1000; };
  const send = (type, pts) => cdp.send('Input.dispatchTouchEvent', {type, timestamp:t += .016, touchPoints:pts.map(([x, y], id) => ({x:box.x + x, y:box.y + y, id}))});
  const mix = (a, b, k) => a.map((p, i) => p.map((v, j) => v + (b[i][j] - v) * k));
  return {
    w:box.width, h:box.height, send, rest, async look() { return box = await where(); },
    async twice(p) { await Promise.all([send('touchStart', [p]), send('touchEnd', []), send('touchStart', [p]), send('touchEnd', [])]); }, // without waiting for an answer in between, which can take longer than a double tap may
    async go(from, to, {steps = 6, hold = 0, lift = true} = {}) { await send('touchStart', from); for (let i = 1; i <= steps; i++) await send('touchMove', mix(from, to, i / steps)); if (hold) { rest(hold); await drawn(page); } if (lift) await send('touchEnd', []); },
    async tap(...p) { await send('touchStart', p); await send('touchEnd', []); },
  };
}
const ready = async (page, hash = 'mirage/t/lineups/all', cam) => {
  await open(page, hash); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  if (cam) await page.locator(`[data-cam="${cam}"]`).tap();
  await rest(page); return hand(page);
};
// nothing moves, and the names and throws have faded in: until they are half there a tap beside them counts for nothing
const rest = page => expect.poll(() => page.evaluate(() => !['cam', 'pads', 'overlay'].some(k => scene._.tw.has(k)) && scene._.M != null), {intervals:[100], timeout:30_000}).toBe(true);
// the page has read the last touch and drawn it
const drawn = page => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r()))));
const pose = page => page.evaluate(() => { const c = scene._.rig.cur; return {az:c.az * 180 / Math.PI, el:c.el * 180 / Math.PI, h:c.h, x:c.t.x, z:c.t.z}; });
const spot = (page, x, y) => page.evaluate(([x, y]) => scene._.surface(x, y).toArray(), [x, y]);
const seen = (page, p) => page.evaluate(p => { const r = scene._.rig, v = r.cam.position.clone().fromArray(p); r.update(); const s = r.project(v); return [s.x, s.y]; }, p);
const near = (a, b, px) => expect(Math.hypot(a[0] - b[0], a[1] - b[1]), `${a.map(Math.round)} should be at ${b.map(Math.round)}`).toBeLessThan(px);
// names make room for each other for a moment after the map moves
const still = async l => { let a, b = JSON.stringify(await l.boundingBox()); do { a = b; await l.page().waitForTimeout(350); await drawn(l.page()); b = JSON.stringify(await l.boundingBox()); } while (a !== b); return JSON.parse(b); };
const turned = (a, b) => ((b - a + 540) % 360) - 180;
// a pixel with neither a name nor a throw next to it
const empty = page => page.evaluate(() => { const c = document.querySelector('#scene'), r = c.getBoundingClientRect(), m = [...document.querySelectorAll('.mk')].filter(e => e.style.visibility === 'visible').map(e => e.getBoundingClientRect()); for (let y = 30; y < r.height - 90; y += 6) for (let x = 20; x < r.width - 20; x += 6) { const X = x + r.left, Y = y + r.top; if (document.elementFromPoint(X, Y) === c && m.every(b => Math.hypot(Math.max(b.left - X, 0, X - b.right), Math.max(b.top - Y, 0, Y - b.bottom)) > 30)) return [x, y]; } });

for (const cam of ['3d', 'top']) {
  test(`one finger moves the map and the spot stays under it (${cam})`, async ({ page }) => {
    const f = await ready(page, 'mirage/ct/positions/1', cam), y0 = await page.evaluate(() => scrollY), a = [f.w * .5, f.h * .35], was = await pose(page);
    // the map takes hold once the finger has clearly moved, so measure from the second stretch
    await f.go([a], [[a[0] + 14, a[1]]], {steps:2, lift:false}); await drawn(page); const p = await spot(page, a[0] + 14, a[1]);
    for (let i = 1; i <= 6; i++) await f.send('touchMove', [[a[0] + 14 + i * 8, a[1] + i * 12]]); await drawn(page);
    near(await seen(page, p), [a[0] + 62, a[1] + 72], 1.5); await f.send('touchEnd', []);
    const now = await pose(page); expect(now.az).toBeCloseTo(was.az, 3); expect(now.h / was.h).toBeGreaterThan(.5); expect(await page.evaluate(() => scrollY)).toBe(y0);
  });
}
test('taking hold of the map does not make it jump, also zoomed in on high ground', async ({ page }) => {
  const f = await ready(page, 'mirage/ct/positions/1'), eye = () => page.evaluate(() => { const r = scene._.rig; r.update(); return [...r.cam.position.toArray(), r.cam.fov]; });
  for (const zoom of [1, 4]) for (const [x, y] of [[.3, .3], [.5, .35], [.65, .5]]) {
    await page.evaluate(([x, y, z]) => { scene.reset(); scene._.tw.stop('cam'); scene.zoom(z, x, y); }, [f.w * x, f.h * y, zoom]); await page.evaluate(() => { const r = scene._.rig; r.cur = {...r.goal, t:r.goal.t.clone()}; }); await drawn(page);
    const was = await eye(), a = [Math.round(f.w * x), Math.round(f.h * y)]; await f.go([a], [[a[0] + 14, a[1]]], {steps:1, lift:false}); await drawn(page);
    const now = await eye(), held = await page.evaluate(() => scene._.rig.held.toArray()); now.forEach((v, i) => expect(v).toBeCloseTo(was[i], 3)); near(await seen(page, held), [a[0] + 14, a[1]], 1); f.rest(200); await f.send('touchEnd', []); await drawn(page);
  }
});
test('a pinch zooms around the fingers and does not turn the map', async ({ page }) => {
  const f = await ready(page), c = [f.w * .5, f.h * .4], was = await pose(page), p = await spot(page, ...c);
  await f.go([[c[0] - 40, c[1] + 8], [c[0] + 40, c[1] - 8]], [[c[0] - 130, c[1] + 20], [c[0] + 130, c[1] - 20]], {hold:120});
  const now = await pose(page); expect(was.h / now.h).toBeGreaterThan(2.2); expect(now.az).toBeCloseTo(was.az, 3); near(await seen(page, p), c, 4);
});
test('a twist turns the map with the fingers', async ({ page }) => {
  const f = await ready(page), c = [f.w * .5, f.h * .45], r = 70, at = d => { const t = d * Math.PI / 180; return [[c[0] - r * Math.cos(t), c[1] - r * Math.sin(t)], [c[0] + r * Math.cos(t), c[1] + r * Math.sin(t)]]; }, was = await pose(page);
  await f.send('touchStart', at(0)); for (let d = 7; d <= 70; d += 7) await f.send('touchMove', at(d)); f.rest(120); await drawn(page); await f.send('touchEnd', []);
  const now = await pose(page), t = turned(was.az, now.az); expect(t).toBeGreaterThan(50); expect(t).toBeLessThan(71); expect(now.h / was.h).toBeCloseTo(1, 1);
});
test('the top view stays north up when the fingers twist', async ({ page }) => {
  const f = await ready(page, 'mirage/t', 'top'), c = [f.w * .5, f.h * .4], was = await pose(page);
  await f.go([[c[0] - 60, c[1]], [c[0] + 60, c[1]]], [[c[0] - 40, c[1] - 45], [c[0] + 40, c[1] + 45]], {hold:120}); expect((await pose(page)).az).toBeCloseTo(was.az, 5);
});
test('two fingers up and down tilt the map, without moving or zooming it', async ({ page }) => {
  const f = await ready(page), y = f.h * .6, a = [[f.w * .35, y], [f.w * .6, y]], was = await pose(page);
  await f.go(a, a.map(([x, y]) => [x, y - 90]), {hold:120}); const low = await pose(page); expect(was.el - low.el).toBeGreaterThan(12); expect(low.az).toBeCloseTo(was.az, 3);
  await f.go(a.map(([x, y]) => [x, y - 90]), a, {hold:120}); expect((await pose(page)).el).toBeGreaterThan(low.el + 12);
});
test('lifting one of two fingers does not make the map jump', async ({ page }) => {
  const f = await ready(page), c = [f.w * .5, f.h * .4]; await f.go([[c[0] - 40, c[1]], [c[0] + 40, c[1]]], [[c[0] - 90, c[1]], [c[0] + 90, c[1]]], {hold:150, lift:false}); const a = await pose(page);
  await f.send('touchEnd', [[c[0] - 90, c[1]]]); await f.send('touchMove', [[c[0] - 87, c[1] + 3]]); f.rest(200); await f.send('touchEnd', []); await drawn(page); expect(await pose(page)).toEqual(a);
});
test('the end of a pinch never opens the place under the last finger', async ({ page }) => {
  const f = await ready(page), url = page.url();
  for (let i = 0; i < 3; i++) { // one finger beside a name, the other on it; the one on the name lifts last
    const c = await page.evaluate(() => { const s = document.querySelector('#scene').getBoundingClientRect(); for (const e of document.querySelectorAll('.mk-place')) { const r = e.getBoundingClientRect(), x = r.x - s.x + r.width / 2, y = r.y - s.y + r.height / 2; if (e.style.visibility === 'visible' && x > 110 && x < s.width - 20 && y > 20 && y < s.height - 80) return [x, y]; } });
    if (!c) break; await f.go([c, [c[0] - 70, c[1]]], [c, [c[0] - 90, c[1]]], {steps:3, hold:80, lift:false}); await f.send('touchEnd', [c]); await f.send('touchEnd', []); await drawn(page); expect(page.url()).toBe(url);
  }
});
test('a double tap zooms in on the spot, a two-finger tap zooms out', async ({ page }) => {
  const f = await ready(page, 'mirage/ct/positions/1'), was = await pose(page), e = await empty(page), p = await spot(page, ...e), hash = page.url();
  await f.twice(e); await expect.poll(async () => +(was.h / (await pose(page)).h).toFixed(1)).toBeGreaterThan(1.7); await rest(page); near(await seen(page, p), e, 2);
  const mid = await pose(page); f.rest(400); await f.tap([f.w * .4, f.h * .4], [f.w * .6, f.h * .4]); await expect.poll(async () => (await pose(page)).h / mid.h).toBeGreaterThan(1.5); await page.waitForTimeout(400); expect(page.url()).toBe(hash);
});
test('moving, pinching and double tapping the map keep a lineup open, one tap closes it', async ({ page }) => {
  const f = await ready(page, 'mirage/t/lineups/catwalk-entrance/mirage-t-s296'); await page.locator('#scene').evaluate(e => e.scrollIntoView({block:'center', behavior:'instant'})); await f.look(); const c = [f.w * .5, f.h * .4], stays = async what => { await page.waitForTimeout(450); expect(page.url(), what).toMatch(/mirage-t-s296$/); };
  await page.waitForTimeout(700); await f.go([c], [[c[0] + 50, c[1] + 30]], {hold:120}); await stays('a drag'); f.rest(500); await f.go([[c[0] - 30, c[1]], [c[0] + 30, c[1]]], [[c[0] - 50, c[1]], [c[0] + 50, c[1]]], {hold:200}); await stays('a pinch');
  f.rest(500); await f.twice(await empty(page)); await stays('a double tap'); f.rest(500); await rest(page); await f.tap(await empty(page)); await expect(page).toHaveURL(/lineups\/catwalk-entrance$/);
});
test('double tap, hold and slide zooms with one hand', async ({ page }) => {
  const f = await ready(page, 'mirage/ct/positions/1'), was = await pose(page), e = await empty(page);
  await f.tap(e); await f.go([e], [[e[0], e[1] + 120]], {hold:80}); expect(was.h / (await pose(page)).h).toBeGreaterThan(1.8);
});
test('a drag or pinch that starts on a name moves the map, a tap on it opens it', async ({ page }) => {
  const f = await ready(page), top = await page.locator('#scene').boundingBox(), l = page.locator('.mk-place').filter({visible:true}).first(), b = await l.boundingBox(), c = [b.x - top.x + b.width / 2, b.y - top.y + b.height / 2], url = page.url(), was = await pose(page), key = await l.getAttribute('data-key');
  await f.go([c], [[c[0] + 50, c[1] + 40]], {hold:120}); const now = await pose(page); expect(Math.hypot(now.x - was.x, now.z - was.z)).toBeGreaterThan(1); expect(page.url()).toBe(url);
  f.rest(350); const k = page.locator(`.mk[data-key="${key}"]`), n = await still(k); await f.tap([n.x - top.x + n.width / 2, n.y - top.y + n.height / 2]); await expect(page).toHaveURL(new RegExp(key));
});
test('a tap just beside a small point opens it', async ({ page }) => {
  const f = await ready(page), find = () => page.evaluate(() => { // a small point with bare map 12 px from it, clearly closer to it than to anything else; above it first, where its name comes up under the finger
    const c = document.querySelector('#scene'), o = c.getBoundingClientRect(), all = [...document.querySelectorAll('.mk')].filter(e => e.style.visibility === 'visible').map(e => [e, e.getBoundingClientRect()]), gap = (r, x, y) => Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom));
    for (const [e, r] of all.filter(([e]) => e.matches('.mk-place.mini'))) for (let a = -1.57; a < 4.7; a += .4) { const x = r.left + r.width / 2 + Math.cos(a) * (r.width / 2 + 12), y = r.top + r.height / 2 + Math.sin(a) * (r.height / 2 + 12); if (y > o.top + 10 && document.elementFromPoint(x, y) === c && all.every(([q, b]) => q === e || gap(b, x, y) > 18) && !document.querySelector('.tools')?.contains(document.elementFromPoint(x, y)) && scene._.beside([x - o.left, y - o.top]) > 20) return {key:e.dataset.key, p:[x - o.left, y - o.top]}; }
  });
  let t; await expect.poll(async () => { const was = t; await rest(page); await drawn(page); t = await find(); return !!t && !!was && t.key === was.key && Math.hypot(t.p[0] - was.p[0], t.p[1] - was.p[1]) < .5; }, {message:'a small point with room beside it, once they have settled', intervals:[250], timeout:45_000}).toBe(true); await f.tap(t.p); await expect(page).toHaveURL(new RegExp(t.key));
});
test('the map glides on after a flick, and a touch stops it', async ({ page }) => {
  await page.emulateMedia({reducedMotion:'no-preference'}); const f = await ready(page, 'mirage/ct/positions/1'), y = f.h * .5;
  const from = f.w * .7, p = await spot(page, from, y); // the spot under the finger goes further than the finger did. Watching it move after letting go is no good: where drawing is slow, the glide is over before the first look
  await f.go([[from, y]], [[from - 110, y]]); await expect.poll(async () => from - (await seen(page, p))[0], {message:'how far the map went, with the finger going 110'}).toBeGreaterThan(140);
  await f.go([[f.w * .3, y]], [[f.w * .3 + 110, y]]); await f.tap([f.w * .5, y]); const s = await pose(page); await page.waitForTimeout(200); await drawn(page); expect(await pose(page)).toEqual(s); expect(page.url()).toMatch(/positions\/c2$/);
});
// a finger on the map never scrolls; a finger anywhere else always does
const scrolled = page => page.evaluate(() => scrollY + document.querySelector('.slab').scrollTop);
async function pull(page, f, sel, dy) { // up or down from the middle of an element
  const box = await f.look(), b = await page.locator(sel).first().boundingBox(), p = [b.x - box.x + b.width / 2, b.y - box.y + b.height / 2], was = await scrolled(page);
  await f.go([p], [[p[0], p[1] + dy]], {steps:10, hold:200}); await drawn(page); await page.waitForTimeout(150); return (await scrolled(page)) - was;
}
test('pulling on the map never scrolls, pulling on anything else does', async ({ page }) => {
  test.slow(); // each pull waits for the map to be drawn, which takes a second or more without a graphics card
  const f = await ready(page); expect(await pull(page, f, '#scene', -110)).toBe(0); expect(await pull(page, f, '.mk-place[style*="visibility: visible"]', -60)).toBe(0);
  for (const sel of ['#tray', '.slab h1', '.row', '[data-reset]']) { expect(await pull(page, f, sel, -80), sel).toBeGreaterThan(30); await expect(page).toHaveURL(/lineups\/all/); await page.evaluate(() => scrollTo(0, 0)); await drawn(page); }
  await page.evaluate(() => scrollTo(0, 60)); await drawn(page); expect(await pull(page, f, '#scene', 90)).toBe(0); // further down the list slides over the map, and then the finger is on the list
  await page.evaluate(() => scrollTo(0, 500)); await drawn(page); expect(await pull(page, f, '.group:nth-child(2) .row', 90)).toBeLessThan(-30);
});
test('the flat map, without 3D, moves and zooms under the fingers too', async ({ page }) => {
  await page.addInitScript(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t, ...a) { return t === 'webgl2' ? null : g.call(this, t, ...a); }; });
  await open(page, 'mirage/t/lineups/all'); expect(await page.evaluate(() => flat)).toBe(true); const f = await hand(page, '#flat'), view = () => page.evaluate(() => ({...fv})), at = (x, y) => page.evaluate(([x, y]) => { const s = document.querySelector('#flat svg'), b = document.querySelector('#flat').getBoundingClientRect(), p = new DOMPoint(x + b.left, y + b.top).matrixTransform(s.getScreenCTM().inverse()); return [p.x, p.y]; }, [x, y]);
  const c = [f.w * .5, f.h * .5], p = await at(...c); await f.go([[c[0] - 30, c[1]], [c[0] + 30, c[1]]], [[c[0] - 110, c[1]], [c[0] + 110, c[1]]], {hold:200}); const z = await view(); expect(z.k).toBeGreaterThan(2); near(await at(...c), p, 6);
  const was = await scrolled(page), url = page.url(); await f.go([c], [[c[0], c[1] + 14]], {steps:1, lift:false}); await drawn(page); const q = await at(c[0], c[1] + 14); await f.send('touchMove', [[c[0], c[1] - 50]]); f.rest(200); await drawn(page); await f.send('touchEnd', []); near(await at(c[0], c[1] - 50), q, 1); expect(await scrolled(page)).toBe(was); expect(page.url()).toBe(url);
  await page.locator('[data-reset]').tap(); expect((await view()).k).toBe(1);
});
test.describe('on a tablet', () => {
  test.use({viewport:{width:1180, height:820}});
  test('pulling on the list scrolls it, pulling on the map does not', async ({ page }) => {
    test.slow(); const f = await ready(page); expect(await pull(page, f, '.row', -120)).toBeGreaterThan(50); await page.evaluate(() => { document.querySelector('.slab').scrollTop = 0; }); await drawn(page); expect(await pull(page, f, '.slab h1', -60)).toBeGreaterThan(20); expect(await pull(page, f, '#scene', -120)).toBe(0);
  });
  test('dragging straight up or down moves the map', async ({ page }) => {
    const f = await ready(page, 'mirage/ct/positions/1'), was = await pose(page), a = [380, 300]; await f.go([a], [[a[0], a[1] + 160]], {hold:120});
    const now = await pose(page); expect(Math.hypot(now.x - was.x, now.z - was.z)).toBeGreaterThan(1); expect(now.el).toBeCloseTo(was.el, 3);
    for (const b of await page.locator('.tools .seg button').all()) { const r = await b.boundingBox(); expect(Math.min(r.width, r.height)).toBeGreaterThanOrEqual(44); }
  });
});

test('numbers are small on a phone, and a tap just beside one still opens it', async ({ page }) => {
  const f = await ready(page, 'dust2/ct/positions/all'), find = () => page.evaluate(() => { // a number with bare map 6 px above it, and no other marker as close to that
    const c = document.querySelector('#scene'), o = c.getBoundingClientRect();
    for (const e of document.querySelectorAll('.mk-position:not(.mini)')) { const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top - 6; gap = m => { const b = m.getBoundingClientRect(); return Math.hypot(Math.max(b.left - x, 0, x - b.right), Math.max(b.top - y, 0, y - b.bottom)); }; if (e.style.visibility === 'visible' && document.elementFromPoint(x, y) === c && [...document.querySelectorAll('.mk')].every(m => m === e || m.style.visibility !== 'visible' || gap(m) > gap(e) + 3)) return {key:e.dataset.key, w:r.width, p:[Math.round(x - o.left), Math.round(y - o.top)]}; }
  });
  let t; await expect.poll(async () => { const was = JSON.stringify(t); await drawn(page); t = await find(); return !!t && JSON.stringify(t) === was; }, 'the numbers have settled').toBe(true); expect(t.w).toBeLessThanOrEqual(22);
  await f.look(); await f.tap(t.p); await expect.poll(() => page.evaluate(() => st.pos), 'the position next to the finger is open').toBe(+t.key);
});

test('a large picture goes with a swipe down, and a swipe sideways shows the next one', async ({ page }) => {
  await open(page); const id = await page.evaluate(() => lineups().find(l => l.standpic && l.groundpic && l.clip).id); await page.evaluate(id => go({view:'lineups', side:id.split('-')[1], id}), id); const big = page.locator('#pic'), on = big.locator('[data-show][aria-pressed=true]');
  await page.locator('.s-stand .big').tap(); await expect(on).toHaveText('Stand'); const f = await hand(page, '#pic .shot'), x = f.w / 2, y = f.h / 2;
  await f.go([[x + 70, y]], [[x - 70, y + 6]]); await expect(on).toHaveText('Straight down'); await f.go([[x - 70, y]], [[x + 70, y]]); await expect(on).toHaveText('Stand');
  await f.go([[x, y]], [[x, y + 30]]); await expect(big, 'a short pull is not enough').toBeVisible(); await f.go([[x, y - 40]], [[x + 8, y + 90]]); await expect(big).toBeHidden(); expect(await page.evaluate(() => st.id), 'the lineup stays open').toBe(id);
});

/* ---- what keeps a slow tablet smooth ---- */
test('every shader is ready before the map shows, not in the middle of its first turn', async ({ page }) => {
  await page.addInitScript(() => { window.__links = []; const P = WebGL2RenderingContext.prototype, f = P.linkProgram; P.linkProgram = function (p) { window.__links.push(typeof scene !== 'undefined' && !!scene?._.st.stored?.on); return f.call(this, p); }; });
  const f = await ready(page); await f.go([[120, 120]], [[260, 130]], {steps:12}); await rest(page); await drawn(page);
  const links = await page.evaluate('__links'); expect(links.length).toBeGreaterThan(8); expect(links.filter(Boolean).length, 'made after the map was there').toBe(0);
});
test('the map is left alone while the page scrolls, and named once that is over', async ({ page }) => {
  await ready(page); await page.waitForFunction('scene._.st.n >= scene._.st.frames', null, {timeout:60_000}); const at = () => page.evaluate(() => document.querySelector('.mk.look, .mk-place:not(.mini)')?.dataset.key ?? null);
  await page.evaluate(() => { window.__named = 0; const f = scene.setMarkers; scene.setMarkers = (...a) => { window.__named++; return f.apply(scene, a); }; });
  await page.evaluate(async () => { const to = document.querySelector('.group:nth-child(3)').getBoundingClientRect().top; for (let i = 1; i <= 12; i++) { scrollTo(0, to * i / 12); await new Promise(r => setTimeout(r, 40)); } });
  expect(await page.evaluate('__named'), 'while it scrolls').toBe(0); await expect.poll(() => page.evaluate('__named'), 'afterwards').toBeGreaterThan(0); await expect.poll(at).toBeTruthy();
});
test('the light of the other side is made ahead, and is taken over when you switch before it is done', async ({ page }) => { test.setTimeout(240_000);
  const sides = () => page.evaluate(() => { const s = scene._.st.stored; return [new Set(s.slots.map(x => x.key).filter(Boolean)).size, s.on?.key === s.next?.key]; });
  await ready(page); await page.waitForFunction('scene._.st.stored.job?.ahead', null, {timeout:90_000}); const was = await page.evaluate('scene._.st.stored.on.key');
  await page.evaluate(() => { location.hash = 'mirage/ct/lineups/all'; }); await page.waitForFunction(k => scene._.st.stored.on.key !== k, was, {timeout:90_000});
  await expect.poll(sides, {timeout:90_000}).toEqual([2, true]); expect(await page.evaluate('scene._.st.stored.slots.length'), 'never more than two').toBe(2);
  await page.evaluate(() => { location.hash = 'mirage/t/lineups/all'; }); await expect.poll(() => page.evaluate('scene._.st.stored.on.key'), {timeout:60_000}).toBe(was);
});
// An old picture of the map used to fade away beside the map while it turned
test('the map is no part of the picture that fades away when you change sides', async ({ page }) => {
  await page.emulateMedia({reducedMotion:'no-preference'}); await ready(page);
  const names = await page.evaluate(async () => { const f = document.startViewTransition, out = new Promise(k => { document.startViewTransition = function (g) { const v = f.call(this, g); v.ready.then(() => k(['map', 'tools'].map(n => getComputedStyle(document.documentElement, `::view-transition-old(${n})`).display)), () => k('skipped')); return v; }; }); location.hash = 'mirage/ct/lineups/all'; return out; });
  expect(names[0], 'the old map').toBe('none'); expect(names[1], 'the old buttons').not.toBe('none'); await expect.poll(() => page.evaluate("'blend' in document.documentElement.dataset")).toBe(false);
});
test('the other side brings its own colours, and nothing of the blend stays behind', async ({ page }) => {
  await page.emulateMedia({reducedMotion:'no-preference'}); await ready(page); await page.evaluate(() => { location.hash = 'mirage/ct/lineups/all'; });
  await expect.poll(() => page.evaluate(() => [getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(), document.documentElement.style.getPropertyValue('--bg')])).toEqual(['rgb(20, 36, 58)', '']);
  await expect(page.locator('#sides [aria-pressed=true]')).toHaveText(/CT/); await expect.poll(() => page.evaluate(() => scene._.M?.id + ' ' + st.side)).toBe('mirage ct');
});
test('a slow tablet turns a smaller picture and rests on a sharp one', async ({ page }) => {
  const f = await ready(page), width = () => page.evaluate(() => document.querySelector('#scene').width), full = await width(); await page.evaluate(() => { const s = scene._.st, c = document.querySelector('#scene'); s.paceFast = () => {}; s.scale = .66; window.__widths = []; new MutationObserver(() => window.__widths.push(c.width)).observe(c, {attributes:true, attributeFilter:['width']}); });
  await f.go([[120, 120]], [[240, 125]], {steps:8, hold:200}); await expect.poll(() => page.evaluate('__widths'), 'while it moves').toContain(Math.round(full * .66)); await expect.poll(width, {timeout:30_000}).toBe(full);
  await page.waitForFunction('scene._.st.n >= scene._.st.frames', null, {timeout:60_000}); expect(await page.evaluate(() => document.querySelector('#scene').style.transform)).toBe('');
});
