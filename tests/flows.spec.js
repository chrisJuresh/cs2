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
test('a small place shows a shape for each type of grenade, and a count when there is more than one lineup', async ({ page }) => {
  await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
  const look = () => page.evaluate(() => { const at = Object.fromEntries(places().map(g => [g.key, g.ls])), out = {got:{}, want:{}};
    for (const e of document.querySelectorAll('.mk-place.mini')) { const ls = at[e.dataset.key]; if (!ls) continue; out.want[e.dataset.key] = Object.keys(TYPES).map(t => [t, ls.filter(l => l.type === t).length]).filter(k => k[1]).map(([t, n]) => t + (n > 1 ? n : '')).join(' ');
      out.got[e.dataset.key] = [...e.querySelectorAll('.mk-one')].filter(k => k.querySelector('path').getBoundingClientRect().width > 4).map(k => k.className.replace("mk-one mk-", "") + k.textContent).join(' '); }
    return out; });
  const all = await look(); expect(Object.keys(all.got).length).toBeGreaterThan(5); expect(all.got).toEqual(all.want);
  const inks = await page.evaluate(() => Object.keys(TYPES).map(t => getComputedStyle(document.querySelector(`.mk-${t} path`)).fill)); expect(new Set(inks).size, 'each type has its own colour').toBe(4);
  await press(page, '[data-type=smoke]'); await expect.poll(async () => { const {got, want} = await look(); return JSON.stringify(got) === JSON.stringify(want) && Object.values(got).every(v => /^smoke\d*$/.test(v)); }).toBe(true);
});
// where the shapes and counts of every small place really are
const shapes = page => page.evaluate(() => { const o = document.querySelector('#labels').getBoundingClientRect(); return [...document.querySelectorAll('.mk-place')].filter(e => e.style.visibility === 'visible').map(e => { const mini = e.matches('.mini'), m = mini && new DOMMatrix(e.style.transform.replace(/ translate\(-50%.*/, ''));
  return {key:e.dataset.key, mini, spot:mini ? [m.e + o.left, m.f + o.top] : null, parts:(mini ? [...e.querySelectorAll('path, .mk-one b')] : [e]).map(q => { const r = q.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }), marks:[...e.querySelectorAll('.mk-one')].map(q => { const r = q.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })}; }); });
test('a small place is centred on its spot, and small on a phone', async ({ page }) => {
  await page.setViewportSize({ width:390, height:844 }); await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  await expect.poll(async () => (await shapes(page)).length).toBeGreaterThan(15);
  await expect.poll(async () => (await shapes(page)).filter(p => p.mini).map(p => { const x = [Math.min(...p.marks.map(r => r[0])), Math.max(...p.marks.map(r => r[2]))], y = [Math.min(...p.marks.map(r => r[1])), Math.max(...p.marks.map(r => r[3]))];
    return Math.hypot((x[0] + x[1]) / 2 - p.spot[0], (y[0] + y[1]) / 2 - p.spot[1]) > 1 || x[1] - x[0] > 32 || y[1] - y[0] > 24 ? p.key : ''; }).filter(Boolean)).toEqual([]);
});
test('small places never cover each other or a label', async ({ page }) => {
  await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
  for (const m of ['mirage', 'inferno', 'nuke']) { await to(page, m + '/t'); await expect.poll(async () => { const R = await shapes(page), over = (a, b) => a[0] < b[2] - .5 && a[2] > b[0] + .5 && a[1] < b[3] - .5 && a[3] > b[1] + .5;
    return R.flatMap((a, i) => R.slice(i + 1).filter(b => a.parts.some(p => b.parts.some(q => over(p, q)))).map(b => a.key + ' + ' + b.key)); }, m).toEqual([]); }
});
test('pressing a shape opens its own place, also where places crowd together', async ({ page }) => {
  await page.setViewportSize({ width:390, height:844 }); await open(page); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect.poll(async () => (await shapes(page)).length).toBeGreaterThan(15); await page.waitForTimeout(600);
  const wrong = await page.evaluate(() => { const out = [], real = go; let got; go = c => { got = c.place; };
    try { for (const e of [...document.querySelectorAll('.mk-place.mini')].filter(e => e.style.visibility === 'visible')) for (const p of e.querySelectorAll('path')) { const r = p.getBoundingClientRect(), x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2, hit = document.elementFromPoint(x, y)?.closest('.mk'); if (!hit) continue; got = null; hit.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, detail:1, clientX:x, clientY:y})); if (got !== e.dataset.key) out.push(`${e.dataset.key} gave ${got}`); } } finally { go = real; }
    return out; });
  expect(wrong).toEqual([]);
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
  await page.evaluate(() => frames[0].postMessage({theme:'light', sky:[0, 90, 1000, 700]}, '*')); await expect(site.locator('html')).toHaveAttribute('data-theme', 'light'); await expect(site.locator('html')).toHaveAttribute('data-sun', 'ct');
  expect(await site.locator('html').evaluate(e => e.style.getPropertyValue('--sky-y')), 'the sky lines up').toBe('90px');
  await site.locator('h1').first().dispatchEvent('pointerdown'); await expect.poll(said).toMatchObject({touched:true});
});
test('a map point that grows stays the size of its words', async ({ page }) => {
  await open(page); expect(await page.locator('#labels .mk').evaluateAll(all => Math.max(...all.map(e => { e.classList.remove('mini'); e.classList.add('big'); return e.offsetWidth; })))).toBeLessThan(320);
});
