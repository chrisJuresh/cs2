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
  await press(page, '.jobs .rank[data-p="0"]'); await expect(page.locator('.why').first()).toContainText(/rarely (both|two at once)/); const other = page.locator('.why .link').first(), name = await other.textContent(); await press(page, '.why .link'); await expect(page.locator('h1')).toContainText(name);
  if (!await page.evaluate(() => flat)) await expect.poll(() => page.locator('.mk-position.dim').first().evaluate(e => +getComputedStyle(e).opacity)).toBeLessThan(.9);
  await press(page, '[data-side=t]'); await expect(page.locator('.ranks .with').first()).toBeVisible(); await expect(page.locator('[data-by=setup]')).toHaveCount(0); await expect(page.locator('[data-by=best]')).toHaveAttribute('aria-pressed', 'true');
});
test('the buy changes the numbers, and links keep it', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const list = () => page.locator('.rank b').allTextContents(), full = await list(); await expect(page.locator('[data-buy=full]')).toHaveAttribute('aria-pressed', 'true');
  await press(page, '[data-buy=pistol]'); await expect(page).toHaveURL(/mirage\/ct\/pistol\/positions\/all$/); await expect(page.locator('[data-buy=pistol]')).toHaveAttribute('aria-pressed', 'true'); expect(await list()).not.toEqual(full);
  await page.reload(); await expect(page.locator('[data-buy=pistol]')).toHaveAttribute('aria-pressed', 'true'); // a spot stays open on the next buy that has it, and a buy that lacks it can't be picked
  const shared = await page.evaluate(() => S().pos.findIndex(p => p.c < 100 && M().sides.ct.on.half.pos.some(q => q.c === p.c))); await press(page, `.rank[data-p="${shared}"]`); const name = await page.locator('h1').textContent(), won = await page.locator('.lead').textContent();
  await press(page, '[data-buy=half]'); await expect(page.locator('h1')).toHaveText(name); await expect(page).toHaveURL(/ct\/half\/positions\/c\d+$/); expect(await page.locator('.lead').textContent()).not.toBe(won);
  const own = await page.evaluate(() => { const o = M().sides.ct.on, i = o.pistol.pos.findIndex(p => p.c >= 100 && !o.full.pos.some(q => q.c === p.c)); return o.pistol.pos[i].c; }); await to(page, `mirage/ct/pistol/positions/c${own}`); await expect(page.locator('[data-buy=full]')).toBeDisabled(); await expect(page.locator('.lead')).toBeVisible();
  const pics = await page.evaluate(() => P().pics); await expect(page.locator('.shot.big')).toHaveCount(pics ? 2 : 0); await expect(page.getByText('no picture of this spot yet')).toHaveCount(pics ? 0 : 1);
  await page.goBack(); await expect(page).toHaveURL(/ct\/half\/positions\/c\d+$/); await expect(page.locator('h1')).toHaveText(name); await page.goBack(); await expect(page).toHaveURL(/ct\/pistol\/positions\/c\d+$/); await expect(page.locator('[data-buy=pistol]')).toHaveAttribute('aria-pressed', 'true');
  await to(page, 'mirage/ct/positions/all'); expect(await list()).toEqual(full);
});
test('lineups are counted for the buy in view', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); const top = () => page.evaluate(() => places()[0].ls[0].id), many = () => page.evaluate(() => matches().length), [a, n] = [await top(), await many()];
  await press(page, '[data-buy=pistol]'); await expect(page.locator('.sh p')).toContainText('pistol rounds'); expect(await top()).not.toBe(a); expect(await many()).toBeLessThan(n); expect(await page.evaluate(() => matches().every(l => l.buy.pistol[0] === count(l)) && matches().some(l => count(l) !== l.buy.full?.[0]))).toBe(true);
  await press(page, '[data-side=ct]'); await expect(page).toHaveURL(/mirage\/ct\/pistol\/lineups\/all$/); await to(page, 'mirage/t/eco/lineups/all/' + a); expect(await page.evaluate(() => [st.id, st.buy])).toEqual([a, 'eco']); await expect(page.locator('.facts')).toContainText('full buys');
});
test('old position links still open the spot they were made for', async ({ page }) => {
  for (const [link, c] of [['mirage/ct/positions/3', 6], ['dust2/t/positions/1', 5], ['mirage/ct/2', 3], ['nuke/ct/positions/c10', 10]]) { await open(page, link); expect(await page.evaluate(() => P()?.c), link).toBe(c); await expect(page).toHaveURL(new RegExp(`positions/c${c}$`)); }
  const id = await page.evaluate(() => lineups('mirage').find(l => l.side === 'ct').id); await to(page, 'mirage/ct/eco/positions/99/' + id); expect(await page.evaluate(() => [st.view, st.id])).toEqual(['lineups', id]); // a lineup under a spot that is gone
});
test('a place or a search can move to another buy', async ({ page }) => {
  const key = (await open(page, 'mirage/t/lineups/all'), await page.evaluate(() => places().find(g => inBuy('pistol', () => places().some(x => x.key === g.key))).key)); await to(page, 'mirage/t/lineups/' + key);
  await expect(page.locator('.sh p')).toContainText('full buys'); await press(page, '[data-buy=pistol]'); await expect(page).toHaveURL(new RegExp('mirage/t/pistol/lineups/' + key + '$')); await expect(page.locator('.sh p')).toContainText('pistol rounds');
  const gone = await page.evaluate(() => { const here = new Set(lineups().filter(l => l.side === 'ct').map(l => l.place)); return inBuy('full', () => lineups().find(l => l.side === 'ct' && ![...here].some(p => words(p).some(w => words(l.place).includes(w))))?.place); });
  if (gone) { await to(page, 'mirage/ct/pistol/lineups/all'); await page.locator('#q').fill(gone); await press(page, '.else button'); await expect(page).toHaveURL(/mirage\/ct\/(half\/|eco\/)?lineups\/all$/); await expect(page.locator('.row').first()).toBeVisible(); }
  await to(page, 'mirage/t/lineups/all'); const type = await page.evaluate(() => Object.keys(TYPES).find(k => lineups().some(l => l.side === 't' && l.type === k) && !inBuy('pistol', () => lineups().some(l => l.side === 't' && l.type === k))));
  if (type) { await press(page, `[data-type=${type}]`); await press(page, '[data-buy=pistol]'); await expect(page.locator('.row').first()).toBeVisible(); await expect(page.locator('[data-type=all]')).toHaveAttribute('aria-pressed', 'true'); }
});
test('Back from a position goes to the same rank', async ({ page }) => {
  await open(page, 'inferno/ct/positions/all'); await press(page, '.ranks li:nth-child(5) .rank'); await expect(page).toHaveURL(/positions\/c\d+$/); await page.goBack(); await back(page, '4');
});
test('search forgives typing and points to other maps', async ({ page }) => {
  await open(page); const q = page.locator('#q');
  for (const w of ['smokes', 'flashes', 'molly', 'flashbang', 'tspawn', 'windw', 'widnow', 'top mid smoke']) { await q.fill(w); await page.waitForTimeout(250); expect(await page.locator('.row').count(), w).toBeGreaterThan(0); }
  await q.fill('qqqq'); await expect(page.locator('.row')).toHaveCount(0); await q.fill('banana'); await expect(page.locator('.else button').first()).toContainText('Inferno');
  await press(page, '.else button'); await expect(page).toHaveURL(/inferno/); expect((await state(page)).q).toBe('banana'); await press(page, '.wipe'); await expect(q).toHaveValue('');
});
test('the skip link stays on the page you are on', async ({ page }) => {
  await open(page, 'inferno/ct/positions/3'); await page.locator('.skip').focus(); await page.keyboard.press('Enter'); await expect.poll(async () => (await state(page)).focus).toBe('H1'); await expect(page).toHaveURL(/inferno\/ct\/positions\/c\d+$/);
});
test('bad and odd links still open something', async ({ page }) => {
  await open(page, 'foo/bar/baz'); await expect(page.locator('h1')).toHaveText('Mirage'); await to(page, '%E0%A4%A'); await expect(page.locator('h1')).toBeVisible();
  const id = await page.evaluate(() => lineups('inferno').find(l => l.side === 't').id); await to(page, 'inferno/ct/lineups/all/' + id); expect(await page.evaluate(() => [st.side, st.id])).toEqual(['t', id]);
});
test('a map label opens its place and keeps focus', async ({ page }) => {
  await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); const l = page.locator('.mk-place').filter({visible:true}).first(); await expect(l).toBeVisible(); await l.focus(); const key = await page.evaluate(() => document.activeElement.dataset.key);
  await page.keyboard.press('Enter'); await expect(page).toHaveURL(new RegExp(key)); expect(await page.evaluate(() => document.activeElement.dataset.key)).toBe(key);
});
test('the map names only the place you open or look at', async ({ page }) => {
  await open(page, 'nuke/t'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
  const named = () => page.evaluate(() => [...document.querySelectorAll('.mk-place')].filter(e => getComputedStyle(e.querySelector('.mk-label')).display !== 'none').map(e => e.dataset.key)); await expect.poll(named).toEqual([]);
  const key = await page.evaluate(() => markers()[1].key), phone = page.viewportSize().width < 700, group = page.locator(`.group[data-g="${key}"]`);
  if (phone) await group.evaluate(e => { const top = document.querySelector('#stage').offsetHeight; scrollBy(0, e.getBoundingClientRect().top - top - 20); }); else await group.locator('.row').first().hover();
  await expect.poll(named).toEqual([key]);
  if (phone) await page.evaluate(() => scrollTo(0, 0)); else await page.locator('.sh h1').hover();
  await expect.poll(named).toEqual([]);
  await page.evaluate(k => document.querySelector(`.mk[data-key="${k}"]`).click(), key); await expect(page).toHaveURL(new RegExp(key)); await expect.poll(named).toEqual([key]);
  expect(await page.locator('.mk-place.active').evaluate(e => e.offsetWidth), 'the name is only as wide as its words').toBeLessThan(220);
  if (!phone) for (let i = 0; i < 2; i++) { await page.goBack(); await page.mouse.move(5, 300); await expect.poll(named).toEqual([]); await group.locator('h2').hover(); await expect.poll(named).toEqual([key]); await group.locator('h2 button').click(); await expect(page).toHaveURL(new RegExp(key)); } // and again after coming back
});
test('a small place shows what is thrown there: a point, or an icon and a count for each type where there is room', async ({ page }) => {
  await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
  const look = () => page.evaluate(() => { const at = Object.fromEntries(places().map(g => [g.key, g.ls])), out = {got:{}, want:{}}, on = e => getComputedStyle(e).display !== 'none';
    for (const e of document.querySelectorAll('.mk-place.mini')) { const ls = at[e.dataset.key], k = Object.keys(TYPES).map(t => [t, ls.filter(l => l.type === t).length]).filter(k => k[1]), point = e.querySelector('.mk-point'), all = e.querySelector('.mk-kinds'), big = e.matches('.mk-big');
      out.want[e.dataset.key] = [big ? 'icons' : 'point', k.length === 1 ? k[0][0] : 'split', k.map(([t, n]) => t + (n > 1 ? n : '')).join(' ')];
      out.got[e.dataset.key] = [on(all) && !on(point) ? 'icons' : on(point) && !on(all) ? 'point' : 'both or neither', point.querySelector('.ic')?.classList[1] ?? (point.style.background.includes('conic') ? 'split' : 'empty'), [...e.querySelectorAll('.mk-kind')].map(k => k.querySelector('.ic').classList[1] + k.textContent).join(' ')]; }
    return out; });
  const all = await look(); expect(Object.keys(all.got).length).toBeGreaterThan(5); expect(all.got).toEqual(all.want);
  await press(page, '[data-type=smoke]'); await expect.poll(async () => { const {got, want} = await look(); return JSON.stringify(got) === JSON.stringify(want) && Object.values(got).every(v => v[1] === 'smoke'); }).toBe(true);
});
test('a phone shows small points on the whole map and opens them when zoomed in', async ({ page }) => {
  await page.setViewportSize({ width:390, height:844 }); await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  const wide = () => page.evaluate(() => [...document.querySelectorAll('.mk-place.mini')].filter(e => e.style.visibility === 'visible').map(e => e.offsetWidth));
  await expect.poll(async () => (await wide()).length).toBeGreaterThan(10); expect(Math.max(...await wide())).toBeLessThanOrEqual(16);
  await page.evaluate(() => scene.zoom(2)); await expect.poll(async () => Math.max(...await wide())).toBeGreaterThan(20);
});
test('small places never cover each other or a label', async ({ page }) => {
  await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
  for (const m of ['mirage', 'inferno', 'nuke']) { await to(page, m + '/t'); await expect.poll(() => page.evaluate(() => { const R = [...document.querySelectorAll('.mk-place')].filter(e => e.style.visibility === 'visible').map(e => { const r = e.getBoundingClientRect(); return [e.dataset.key, r.left, r.top, r.right, r.bottom]; });
    return R.flatMap((a, i) => R.slice(i + 1).filter(b => a[1] < b[3] - .5 && a[3] > b[1] + .5 && a[2] < b[4] - .5 && a[4] > b[2] + .5).map(b => a[0] + ' + ' + b[0])); }), m).toEqual([]); }
});
test('the floor returns after a lineup on the lower one', async ({ page }) => {
  await open(page, 'vertigo/t'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  const id = await page.evaluate(() => lineups().find(l => l.side === 't' && isLow(l.land[2]) && isLow(l.stand[2]) && under(...l.land))?.id); test.skip(!id, 'no such lineup in this data');
  await page.evaluate(id => go({id}), id); await expect.poll(() => page.evaluate(() => st.level)).toBe('lower'); await press(page, '[data-close]'); await expect.poll(() => page.evaluate(() => st.level)).toBe('upper');
});
test('the lineup reticle can be switched on, and stays on', async ({ page }) => {
  await open(page); await press(page, '.group:nth-child(2) .row'); await expect(page).toHaveURL(/-t-/);
  const mark = () => page.evaluate(() => getComputedStyle(document.querySelector('.big.aim'), '::after').backgroundImage), button = name => page.getByRole('button', {name, exact:true});
  await expect(button('Crosshair')).toHaveAttribute('aria-pressed', 'true'); expect(await mark()).not.toContain('reticle.svg');
  await button('Lineup reticle').click(); await expect(button('Lineup reticle')).toHaveAttribute('aria-pressed', 'true'); await expect(button('Crosshair')).toHaveAttribute('aria-pressed', 'false'); expect(await mark()).toContain('reticle.svg');
  expect(await page.evaluate(async () => { const i = new Image(); i.src = 'assets/reticle.svg'; await i.decode(); return i.naturalWidth / i.naturalHeight; })).toBeCloseTo(16 / 9, 2);
  await page.reload(); await settled(page); await expect(button('Lineup reticle')).toHaveAttribute('aria-pressed', 'true'); expect(await mark()).toContain('reticle.svg');
  await button('Crosshair').click(); expect(await mark()).not.toContain('reticle.svg');
});
test('a lineup shows where to stand and the ground to line up on', async ({ page }) => {
  await open(page); const id = await page.evaluate(() => lineups().find(l => l.standpic && l.groundpic)?.id); test.skip(!id, 'no such lineup in this data');
  await to(page, `mirage/${id.split('-')[1]}/lineups/all/${id}`);
  for (const w of ['stand', 'ground']) { const i = page.locator(`#slab img[src*="${id}-${w}."]`); await i.scrollIntoViewIfNeeded(); await expect.poll(() => i.evaluate(i => i.complete && i.naturalWidth), {timeout:30_000}).toBeGreaterThan(0); expect(await i.getAttribute('alt')).toBeTruthy(); }
  await page.locator('#slab button', {has:page.locator(`img[src*="${id}-stand."]`)}).click(); await expect(page.locator('#pic')).toBeVisible(); await expect(page.locator('#pic img')).toHaveAttribute('src', new RegExp(id + '-stand'));
});
test('a throw that needs an open door says so', async ({ page }) => {
  await open(page); await press(page, '.group:nth-child(2) .row'); await expect(page).toHaveURL(/-t-/); await expect(page.locator('#slab .note')).toHaveCount(0);
  await page.evaluate(() => { LU(st.id).doors = 'away'; drawSlab(); }); await expect(page.locator('#slab .note')).toContainText('swung away from you');
});
test('inside another page it says what is open, and follows that page\'s light or dark', async ({ page }) => {
  await flatOnly(page); await page.route('**/holder.html', r => r.fulfill({contentType:'text/html', body:'<!doctype html><script>window.heard = []; onmessage = e => heard.push(e.data);</script><iframe src="/#mirage/t" style="width:1000px;height:600px"></iframe>'}));
  await page.goto('/holder.html'); const said = () => page.evaluate(() => heard.at(-1)), site = page.frameLocator('iframe'), go = h => page.evaluate(h => { document.querySelector('iframe').src = '/#' + h; }, h);
  await expect.poll(said).toEqual({book:1, at:'#mirage/t/lineups/all', open:false, touched:false}); await expect(site.locator('.mark')).toBeHidden(); await expect(site.locator('[data-theme-to]')).toHaveCount(0);
  await go('nuke/ct/positions/1'); await expect.poll(said).toEqual({book:1, at:'#nuke/ct/positions/c0', open:true, touched:false});
  await page.evaluate(() => frames[0].postMessage({theme:'light', sky:[0, 90, 1000, 700]}, '*')); await expect(site.locator('html')).toHaveAttribute('data-theme', 'light'); await expect(site.locator('html')).toHaveAttribute('data-sun', 'ct');
  expect(await site.locator('html').evaluate(e => e.style.getPropertyValue('--sky-y')), 'the sky lines up').toBe('90px');
  await site.locator('h1').first().dispatchEvent('pointerdown'); await expect.poll(said).toMatchObject({touched:true});
});
test('a map point that grows stays the size of its words', async ({ page }) => {
  await open(page); expect(await page.locator('#labels .mk').evaluateAll(all => Math.max(...all.map(e => { e.classList.remove('mini'); e.classList.add('big'); return e.offsetWidth; })))).toBeLessThan(320);
});
