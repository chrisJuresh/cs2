// Saving maps on the device: in the browser's own storage, and through the Android app
import { readFileSync } from 'node:fs'; import { test, expect, open, settled } from './page.js'; import { site } from './serve.mjs';
const held = page => page.evaluate(async () => ({workers:(await navigator.serviceWorker.getRegistrations()).length, stores:await caches.keys(), files:await caches.has('kept') ? (await (await caches.open('kept')).keys()).length : 0}));
const row = (page, name) => page.locator('.kept li').filter({hasText:name}), menu = async page => { await page.locator('[data-keep]').click(); await expect(page.locator('.kept li')).toHaveCount(10); };
const save = async (page, name) => { await menu(page); await row(page, name).getByRole('button', {name:'Save'}).click(); await expect(row(page, name)).toContainText('Saved', {timeout:60_000}); };

test('nothing is kept until somebody asks for it', async ({ page }) => {
  await open(page); await page.evaluate(() => Offline.sync()); expect(await held(page)).toEqual({workers:0, stores:[], files:0});
});
test('a saved map opens with no connection, with its clips, and goes again', async ({ page, context }) => {
  await open(page, 'mirage/t'); await save(page, 'Mirage'); await expect(row(page, 'Nuke').getByRole('button')).toHaveText('Save');
  await context.setOffline(true); await page.reload(); await settled(page); await expect(page.locator('h1')).toHaveText('Mirage'); expect(await page.evaluate(async () => [flat || scene._.M.id === 'mirage', (await fetch('/models/mirage.js')).ok])).toEqual([true, true]); // flat where the browser draws no 3D
  expect(await page.evaluate(async () => { const r = await fetch(`http://localhost:${location.port}/media/clips/mirage/made-up.mp4`, {headers:{range:'bytes=2-4'}}); return [r.status, r.headers.get('content-range'), r.headers.get('content-type'), await r.text()]; })).toEqual([206, 'bytes 2-4/6', 'video/mp4', '345']); // as a clip is asked for
  await menu(page); await context.setOffline(false); await row(page, 'Mirage').getByRole('button', {name:'Remove'}).click(); await expect(row(page, 'Mirage').getByRole('button')).toHaveText('Save'); await expect.poll(() => held(page)).toEqual({workers:0, stores:[], files:0});
});
test('a later release shows at once, and is there without a connection', async ({ page, context }) => {
  const old = site({'/practice.cfg':'the first'}), next = site({'/practice.cfg':'the second'}); await new Promise(k => old.listen(0, '127.0.0.1', k)); const { port } = old.address(), home = `http://127.0.0.1:${port}/#mirage/t`, shown = () => page.evaluate(async () => (await fetch('/practice.cfg')).text());
  try {
    await page.goto(home); await settled(page); await save(page, 'Mirage'); await page.reload(); await settled(page); expect(await shown()).toBe('the first');
    old.closeAllConnections(); await new Promise(k => old.close(k)); await new Promise(k => next.listen(port, '127.0.0.1', k)); await fetch(`http://127.0.0.1:${port}/build.txt`); // which takes that server a second
    await page.reload(); await settled(page); expect(await shown()).toBe('the second'); await page.evaluate(() => Offline.sync()); await expect.poll(() => page.evaluate(async () => (await Offline.state()).end)).toBe('KEPT');
    await context.setOffline(true); await page.reload(); await settled(page); expect(await shown()).toBe('the second');
  } finally { for (const s of [old, next]) { s.closeAllConnections(); s.close(); } }
});
test('without a connection half of a later release is not mixed with the one before', async ({ page, context }) => {
  await open(page, 'mirage/t'); await save(page, 'Mirage');
  await page.evaluate(async () => { const c = await caches.open('kept'), at = location.origin + '/.kept/', now = await (await c.match(at + 'now')).text(); await c.put(at + 'next', new Response(now.replace(/^\w{64}( \d+ \S+ page \/style\.css)$/m, 'f'.repeat(64) + '$1'))); await c.put(at + 'build', new Response('later')); (await navigator.serviceWorker.ready).active.postMessage('lists'); });
  await context.setOffline(true); await page.reload(); await settled(page); expect(await page.evaluate(() => getComputedStyle(document.querySelector('.foot')).display)).toBe('flex');
});
test('inside the Android app the app keeps the maps, and the page shows how far it is', async ({ page }) => {
  await page.addInitScript(() => { const appHeard = window.appHeard = [], s = {groups:{page:[5e6, 5e6], mirage:[0, 1e8], nuke:[8e7, 8e7]}, wanted:['nuke'], busy:false, done:0, total:0, end:'KEPT'};
    window.cs2App = {version:() => 0, color:c => appHeard.push('color ' + c), state:() => JSON.stringify(s), sync:() => appHeard.push('sync'), want:m => { appHeard.push('want ' + m); s.wanted.push('mirage'); s.busy = true; s.groups.mirage[0] = 5e7; s.done = 135e6; s.total = 185e6; }, drop:m => appHeard.push('drop ' + m), quit:() => { appHeard.push('quit'); s.busy = false; s.wanted.pop(); }, update:v => { appHeard.push('update ' + v); dispatchEvent(new CustomEvent('cs2update', {detail:true})); }}; });
  await open(page); expect(await page.evaluate(() => appHeard[0])).toMatch(/^color #[0-9a-f]{6}$/); await page.locator('[data-keep]').click(); await expect(page.locator('.kept li')).toHaveCount(2); await expect(row(page, 'Nuke')).toContainText('Saved');
  await row(page, 'Mirage').getByRole('button').click(); await expect(row(page, 'Mirage')).toContainText('50%'); await expect(page.locator('.far')).toHaveText('135 MB of 185 MB'); await page.getByRole('button', {name:'Stop'}).click(); await expect(row(page, 'Mirage').getByRole('button')).toHaveText('Save');
  await page.getByRole('button', {name:'Update the app'}).click(); await expect.poll(() => page.evaluate(() => appHeard.filter(s => !/^(color|sync)/.test(s)))).toEqual(['want mirage', 'quit', 'update ' + JSON.parse(readFileSync(new URL('../android/made.json', import.meta.url), 'utf8')).version]); expect(await held(page)).toEqual({workers:0, stores:[], files:0});
});
