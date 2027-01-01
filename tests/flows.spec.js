// Real clicks and taps: Back, keeping your place, search, floors, focus and bad links
import { test, expect, open, to, settled, state, flatOnly } from './page.js';
const press = async (page, sel) => { const e = page.locator(sel).first(); await e.evaluate(e => e.scrollIntoView({block:'center'})); await (page.viewportSize().width < 700 ? e.tap() : e.click()); };
const back = async (page, focus) => expect.poll(async () => { const v = await state(page); return [v.focus, v.inView]; }).toEqual([focus, true]);
const last = async page => (await state(page)).hash.split('/').pop();

test('Back returns to the place you opened', async ({ page }) => {
  await open(page); await press(page, '.group:nth-child(5) h2 button'); await expect(page).toHaveURL(/lineups\/\w/); await expect.poll(async () => (await state(page)).focus).toBe('H1');
  const place = (await state(page)).hash.split('/')[3]; await page.goBack(); await back(page, place);
});
test('the on-page Back returns to the row', async ({ page }) => {
  await open(page); await press(page, '.group:nth-child(6) .row'); await expect(page).toHaveURL(/-t-/); const id = await last(page); await press(page, '[data-close]'); await back(page, id);
});
test('Back keeps the search, Forward and reload keep the lineup', async ({ page }) => {
  await open(page); await page.locator('#q').fill('flash'); await expect.poll(async () => (await state(page)).q).toBe('flash'); await page.waitForTimeout(400); const n = await page.locator('.row').count();
  await press(page, '.group:nth-child(2) .row'); await expect(page).toHaveURL(/-t-/); const id = await last(page);
  await page.goBack(); await back(page, id); expect((await state(page)).q).toBe('flash'); expect(await page.locator('.row').count()).toBe(n);
  await page.goForward(); await expect(page).toHaveURL(new RegExp(id + '$')); await page.reload(); await settled(page); await expect(page).toHaveURL(new RegExp(id + '$'));
});
test('positions are listed best first', async ({ page }) => {
  await open(page, 'inferno/t/positions/all');
  const scores = (await page.locator('.rank .v:nth-of-type(2)').allTextContents()).map(t => +t.replace(/\D/g, '')); expect(scores.length).toBe(10); expect(scores.every(n => n > 0)).toBe(true); expect(scores).toEqual([...scores].sort((a, b) => b - a));
  const at = name => page.evaluate(n => S().pos.findIndex(p => p.name === n), name); expect(await at('Top banana, entering B')).toBe(0); expect(await at('Half wall')).toBeGreaterThan(2); // common, but loses more rounds than average
});
test('positions can be ordered by kills', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const names = () => page.locator('.rank b').allTextContents(), best = await names();
  await press(page, '[data-by=kills]'); await expect(page.locator('[data-by=kills]')).toHaveAttribute('aria-pressed', 'true');
  const n = (await page.locator('.rank .v:nth-of-type(2)').allTextContents()).map(parseFloat), kills = await names(); expect(n.length).toBe(10); expect(n).toEqual([...n].sort((a, b) => b - a)); expect(kills).not.toEqual(best); expect([...kills].sort()).toEqual([...best].sort());
  await press(page, '.ranks li:nth-child(2) .rank'); await expect(page.locator('h1')).toHaveText(kills[1]); await press(page, '[aria-label="Next position"]'); await expect(page.locator('h1')).toHaveText(kills[2]);
  await press(page, '[data-pos]'); await press(page, '[data-by=best]'); expect(await names()).toEqual(best);
});
test('the setup shows who covers what, for CTs only', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); await press(page, '[data-by=setup]'); await expect(page.locator('.jobs li')).toHaveCount(5); await expect(page.locator('.jobs .rank')).toHaveCount(10);
  const held = (await page.locator('.jobs li > .v').allTextContents()).map(parseFloat); expect(held).toEqual([...held].sort((a, b) => b - a));
  if (!await page.evaluate(() => flat)) { await expect(page.locator('.mk-join')).toHaveCount(5); await expect(page.locator('.mk-position.ring').first()).toBeAttached(); }
  await press(page, '.jobs .rank[data-p="0"]'); await expect(page.locator('.why').first()).toContainText('rarely both'); const other = page.locator('.why .link').first(), name = await other.textContent(); await press(page, '.why .link'); await expect(page.locator('h1')).toContainText(name);
  if (!await page.evaluate(() => flat)) await expect.poll(() => page.locator('.mk-position.dim').first().evaluate(e => +getComputedStyle(e).opacity)).toBeLessThan(.9);
  await press(page, '[data-side=t]'); await expect(page.locator('.ranks .with').first()).toBeVisible(); await expect(page.locator('[data-by=setup]')).toHaveCount(0); await expect(page.locator('[data-by=best]')).toHaveAttribute('aria-pressed', 'true');
});
test('Back from a position goes to the same rank', async ({ page }) => {
  await open(page, 'inferno/ct/positions/all'); await press(page, '.ranks li:nth-child(5) .rank'); await expect(page).toHaveURL(/positions\/5$/); await page.goBack(); await back(page, '4');
});
test('search forgives typing and points to other maps', async ({ page }) => {
  await open(page); const q = page.locator('#q');
  for (const w of ['smokes', 'flashes', 'molly', 'flashbang', 'tspawn', 'windw', 'widnow', 'top mid smoke']) { await q.fill(w); await page.waitForTimeout(250); expect(await page.locator('.row').count(), w).toBeGreaterThan(0); }
  await q.fill('qqqq'); await expect(page.locator('.row')).toHaveCount(0); await q.fill('banana'); await expect(page.locator('.else button').first()).toContainText('Inferno');
  await press(page, '.else button'); await expect(page).toHaveURL(/inferno/); expect((await state(page)).q).toBe('banana'); await press(page, '.wipe'); await expect(q).toHaveValue('');
});
test('the skip link stays on the page you are on', async ({ page }) => {
  await open(page, 'inferno/ct/positions/3'); await page.locator('.skip').focus(); await page.keyboard.press('Enter'); await expect.poll(async () => (await state(page)).focus).toBe('H1'); await expect(page).toHaveURL(/inferno\/ct\/positions\/3/);
});
test('bad and odd links still open something', async ({ page }) => {
  await open(page, 'foo/bar/baz'); await expect(page.locator('h1')).toHaveText('Mirage'); await to(page, '%E0%A4%A'); await expect(page.locator('h1')).toBeVisible();
  const id = await page.evaluate(() => lineups('inferno').find(l => l.side === 't').id); await to(page, 'inferno/ct/lineups/all/' + id); expect(await page.evaluate(() => [st.side, st.id])).toEqual(['t', id]);
});
test('a map label opens its place and keeps focus', async ({ page }) => {
  await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); const l = page.locator('.mk:not(.mini)').first(); await expect(l).toBeAttached(); await l.focus(); const key = await page.evaluate(() => document.activeElement.dataset.key);
  await page.keyboard.press('Enter'); await expect(page).toHaveURL(new RegExp(key)); expect(await page.evaluate(() => document.activeElement.dataset.key)).toBe(key);
});
test('a place with one type of grenade shows its icon on the map', async ({ page }) => {
  await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  const want = await page.evaluate(() => Object.fromEntries(places().map(g => [g.key, [...new Set(g.ls.map(l => l.type))]]))); await expect(page.locator('.mk.mini.typed').first()).toBeAttached();
  const got = await page.evaluate(() => [...document.querySelectorAll('.mk-place.mini')].map(e => { const i = e.querySelector('.mk-type'); return [e.dataset.key, i && getComputedStyle(i).display !== 'none' ? i.className : '']; }));
  for (const [key, cls] of got) expect(cls, key).toBe(want[key].length === 1 ? `mk-type ic ${want[key][0]}` : '');
});
test('the floor returns after a lineup on the lower one', async ({ page }) => {
  await open(page, 'vertigo/t'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  const id = await page.evaluate(() => lineups().find(l => l.side === 't' && isLow(l.land[2]) && isLow(l.stand[2]) && under(...l.land))?.id); test.skip(!id, 'no such lineup in this data');
  await page.evaluate(id => go({id}), id); await expect.poll(() => page.evaluate(() => st.level)).toBe('lower'); await press(page, '[data-close]'); await expect.poll(() => page.evaluate(() => st.level)).toBe('upper');
});
test('inside another page it says what is open, and follows that page\'s light or dark', async ({ page }) => {
  await flatOnly(page); await page.route('**/holder.html', r => r.fulfill({contentType:'text/html', body:'<!doctype html><script>window.heard = []; onmessage = e => heard.push(e.data);</script><iframe src="/#mirage/t" style="width:1000px;height:600px"></iframe>'}));
  await page.goto('/holder.html'); const said = () => page.evaluate(() => heard.at(-1)), site = page.frameLocator('iframe'), go = h => page.evaluate(h => { document.querySelector('iframe').src = '/#' + h; }, h);
  await expect.poll(said).toEqual({book:1, at:'#mirage/t/lineups/all', open:false, touched:false}); await expect(site.locator('.mark')).toBeHidden(); await expect(site.locator('[data-theme-to]')).toHaveCount(0);
  await go('nuke/ct/positions/1'); await expect.poll(said).toEqual({book:1, at:'#nuke/ct/positions/1', open:true, touched:false});
  await page.evaluate(() => frames[0].postMessage({theme:'light'}, '*')); await expect(site.locator('html')).toHaveAttribute('data-theme', 'light'); await expect(site.locator('html')).toHaveAttribute('data-sun', 'ct');
  await site.locator('h1').first().dispatchEvent('pointerdown'); await expect.poll(said).toMatchObject({touched:true});
});
