// Every model loads and is really drawn
import { test, expect, MAPS, open } from './page.js';
for (const map of MAPS) test(`${map} in 3D`, async ({ page }) => {
  await open(page, map + '/t'); await expect(page.locator('#flat')).toBeHidden(); await expect(page.locator('#scene')).toBeVisible(); await expect(page.locator('.mk').first()).toBeAttached(); await page.waitForTimeout(500);
  // the walls, roofs and ceilings that were cut off still cast shade, and every storey knows where the sky is
  expect(await page.evaluate('(() => { const m = scene._.M; return m.real.length > 0 && Object.values(m.levels).every(l => l.tSky.value.image.width > 1); })()'), 'light of the real map').toBe(true);
  await page.addStyleTag({content:'#labels,#tools,#still,.top,.tray{visibility:hidden!important}'}); // the model alone
  const shot = await page.screenshot({clip:{x:60, y:80, width:page.viewportSize().width * .55, height:page.viewportSize().height * .7}});
  const share = await page.evaluate(async b => { // pixels that differ sharply from their neighbour: a soft empty backdrop has none
    const i = new Image(); i.src = 'data:image/png;base64,' + b; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let n = 0;
    for (let k = 4; k < d.length; k += 4) if (Math.abs(d[k] - d[k - 4]) > 12) n++; return n / (d.length / 4); }, shot.toString('base64'));
  expect(share, 'share of the picture with detail in it').toBeGreaterThan(.02);
});
// A CT and a T stand on every spawn point, and step aside for the view from a lineup that starts there
test('players stand on the spawns, but not in the way of a lineup', async ({ page }) => {
  await open(page, 'mirage/t'); const seen = () => page.evaluate('scene._.M.players.filter(o => o.visible).length'); await expect.poll(seen).toBeGreaterThan(1);
  await page.evaluate("(() => { const l = lineups('mirage').find(l => l.spawn && l.side === 't'); location.hash = ['mirage', 't', 'lineups', slug(l.place), l.id].join('/'); })()"); await expect.poll(() => page.evaluate('st.id')).toBeTruthy(); await page.waitForTimeout(800); expect(await seen()).toBeGreaterThan(1);
  await page.evaluate('scene.stand(true)'); await expect.poll(seen, {timeout:30_000}).toBe(0);
  await page.evaluate('scene.stand(false)'); await expect.poll(seen, {timeout:30_000}).toBeGreaterThan(1);
});
// A label stands above its place, so the ones at the far edge of a map are the first to run out of room
for (const [hash, width, height] of [['mirage/t/lineups/all', 788, 1050], ['cache/t/lineups/all', 360, 640], ['dust2/ct/lineups/all', 412, 818], ['mirage/t/lineups/all', 1260, 840]]) test(`no label is cut off: ${hash} at ${width} px`, async ({ page }) => {
  await page.setViewportSize({width, height}); await open(page, hash); await expect(page.locator('.mk').first()).toBeAttached(); await page.waitForTimeout(1200);
  const cut = async () => { await page.evaluate(() => scene.setMarkers(markers().map(m => ({...m, look:true})))); // the map names one place at a time; here it names them all at once
    await expect(page.locator('.mk-place:not(.mini)').filter({visible:true}).first()).toBeVisible(); await expect(page.locator('.mk-place.mini').filter({visible:true})).toHaveCount(0);
    return page.evaluate(() => { const s = document.querySelector('#stage').getBoundingClientRect(), right = innerWidth > 899 ? document.querySelector('#slab').getBoundingClientRect().left : s.right;
      return [...document.querySelectorAll('.mk:not(.mini)')].filter(e => e.checkVisibility({visibilityProperty:true})).filter(e => { const r = e.getBoundingClientRect(); return r.width > 220 || r.top < s.top || r.left < s.left || r.right > right; }).map(e => e.textContent); }); };
  expect(await cut()).toEqual([]);
  const b = await page.locator('#scene').boundingBox(), x = Math.min(b.width, 700) / 2, y = b.y + b.height / 2; // and none when it is zoomed into, which puts places at every edge
  await page.mouse.move(x, y); for (let i = 0; i < 3; i++) { await page.mouse.wheel(0, -240); await page.waitForTimeout(250); } await page.waitForTimeout(900);
  expect(await cut(), 'zoomed in').toEqual([]);
});
// Water, leaves, rain and fire move while the view rests, but never unseen and never for people who asked for less motion
const clock = page => page.evaluate('scene._.st.light.uTime.value'), nudge = page => page.evaluate('scene.zoom(1.02)');
for (const map of ['anubis', 'train', 'overpass']) test(`${map} moves at rest and stops when nobody looks`, async ({ page }) => {
  test.setTimeout(180_000); await page.setViewportSize({width:480, height:520}); await page.emulateMedia({reducedMotion:'no-preference'}); await open(page, map + '/ct'); await nudge(page);
  await page.waitForFunction('scene.info.moving && scene.info.idle', null, {polling:'raf', timeout:110_000}); // a slow machine gives up after a few frames, so look at every one
  const a = await clock(page); await nudge(page); await expect.poll(() => clock(page)).toBeGreaterThan(a);
  await page.evaluate(() => { Object.defineProperty(document, 'hidden', {configurable:true, get:() => true}); document.dispatchEvent(new Event('visibilitychange')); });
  await expect.poll(() => page.evaluate('scene.info.idle && !scene.info.moving'), {timeout:60_000}).toBe(true); const b = await clock(page); await page.waitForTimeout(700); expect(await clock(page), 'time while hidden').toBe(b);
  await page.evaluate(() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }); await nudge(page); await expect.poll(() => clock(page)).toBeGreaterThan(b);
});
test('nothing moves for people who asked for less motion', async ({ page }) => {
  await page.setViewportSize({width:480, height:520}); await page.emulateMedia({reducedMotion:'reduce'}); await open(page, 'anubis/ct'); await nudge(page); await expect.poll(() => page.evaluate('scene.info.idle && scene.info.frames'), {timeout:60_000}).toBe(20);
  expect(await page.evaluate('scene.info.moving')).toBe(false); expect(await clock(page)).toBe(0);
});
