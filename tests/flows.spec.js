// Real clicks and taps: Back, keeping your place, search, floors, focus and bad links
import { test, expect, open, to, settled, state, flatOnly, bare, standstill } from './page.js';
const press = async (page, sel) => { const e = page.locator(sel).first(); await e.evaluate(e => e.scrollIntoView({block:'center'})); await (page.viewportSize().width < 700 ? e.tap() : e.click()); };
const back = async (page, focus) => expect.poll(async () => { const v = await state(page); return [v.focus, v.inView]; }).toEqual([focus, true]);
const last = async page => (await state(page)).hash.split('/').pop();

test('Back returns to the place you opened', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); await press(page, '.group:nth-child(5) h2 button'); await expect(page).toHaveURL(/lineups\/\w/); await expect.poll(async () => (await state(page)).focus).toBe('H1');
  const place = (await state(page)).hash.split('/')[3]; await page.goBack(); await back(page, place);
});
test('the on-page Back returns to the row', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); await press(page, '.group:nth-child(6) .row'); await expect(page).toHaveURL(/-t-/); const id = await last(page); await press(page, '[data-close]'); await back(page, id);
});
for (const kind of ['3D', 'flat']) test(`pressing the bare map steps out of a lineup, then out of its place (${kind})`, async ({ page }) => {
  if (kind === 'flat') await page.addInitScript(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t, ...a) { return t === 'webgl2' ? null : g.call(this, t, ...a); }; });
  await open(page, 'mirage/t/lineups/catwalk-entrance/mirage-t-s296'); test.skip(kind === '3D' && await page.evaluate(() => flat), 'no 3D in this browser here');
  const phone = page.viewportSize().width < 700, out = async () => { if (phone) await page.locator(kind === 'flat' ? '#flat' : '#scene').evaluate(e => e.scrollIntoView({block:'center', behavior:'instant'})); await standstill(page, 1500); let p; await expect.poll(async () => !!(p = await bare(page))).toBe(true); await (phone ? page.touchscreen.tap(...p) : page.mouse.click(...p)); };
  await out(); await expect(page).toHaveURL(/lineups\/catwalk-entrance$/); if (phone) expect(await page.evaluate(() => scrollY), 'the map is in view').toBe(0); else await back(page, 'mirage-t-s296');
  await out(); await expect(page).toHaveURL(/lineups\/all$/); await out(); await page.waitForTimeout(500); await expect(page).toHaveURL(/lineups\/all$/);
  await page.goBack(); await page.goBack(); await expect(page).toHaveURL(/mirage-t-s296$/);
});
test('moving the map, or pressing the name of the lineup, does not close it', async ({ page }) => {
  await open(page, 'mirage/t/lineups/catwalk-entrance/mirage-t-s296'); test.skip(page.viewportSize().width < 700 || await page.evaluate(() => flat), 'for a mouse on the 3D map'); await page.waitForTimeout(1500);
  const [x, y] = await bare(page); await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + 60, y + 30, {steps:4}); await page.mouse.up(); await page.mouse.click(x, y, {button:'right'}); await page.waitForTimeout(800); await page.locator('.mk-place.active').click(); await page.waitForTimeout(400); await expect(page).toHaveURL(/mirage-t-s296$/);
});
test('with a lineup open the rest is faint, and a press switches to it', async ({ page }) => {
  await open(page, 'mirage/t/lineups/stairs/mirage-t-s206'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); const phone = page.viewportSize().width < 700, press = p => phone ? page.touchscreen.tap(...p) : page.mouse.click(...p);
  const look = async () => { if (phone) await page.locator('#scene').evaluate(e => e.scrollIntoView({block:'center', behavior:'instant'})); await standstill(page, 1800); }; await look();
  const faint = page.locator('.mk-place.faint').filter({visible:true}); await expect.poll(() => faint.count()).toBeGreaterThan(8); await expect.poll(() => faint.first().evaluate(e => +getComputedStyle(e).opacity)).toBeLessThan(.4);
  // most of the map still leads out, also for a finger
  const room = await page.evaluate(() => { const c = document.querySelector('#scene'), r = c.getBoundingClientRect(), finger = innerWidth < 700, all = [...document.querySelectorAll('.mk.faint')].filter(e => e.style.visibility === 'visible').map(e => e.getBoundingClientRect()); let n = 0, out = 0;
    for (let y = r.top + 5; y < Math.min(r.bottom, innerHeight); y += 7) for (let x = 5; x < r.right; x += 7) { if (document.elementFromPoint(x, y)?.closest('#scene, .mk') == null) continue; n++; const d = finger ? 12 : 9; if (document.elementFromPoint(x, y) === c && scene._.beside([x - r.left, y - r.top]) > d && (!finger || all.every(b => Math.hypot(Math.max(b.left - x, 0, x - b.right), Math.max(b.top - y, 0, y - b.bottom)) > d))) out++; } return out / n; });
  expect(room, 'share of the map that leads out').toBeGreaterThan(.6);
  // another lineup for the same place: a point
  const at = () => page.evaluate(() => { const c = document.querySelector('#scene'), r = c.getBoundingClientRect(), all = [...document.querySelectorAll('.mk')].filter(e => e.style.visibility === 'visible').map(e => e.getBoundingClientRect()); for (let y = r.top + 20; y < Math.min(r.bottom, innerHeight) - 90; y += 5) for (let x = r.left + 20; x < r.right - 20; x += 5) if (scene._.beside([x - r.left, y - r.top]) < 4 && document.elementFromPoint(x, y) === c && all.every(b => Math.hypot(Math.max(b.left - x, 0, x - b.right), Math.max(b.top - y, 0, y - b.bottom)) > 15)) return [x, y]; });
  let p; await expect.poll(async () => !!(p = await at())).toBe(true); await press(p); await expect(page).toHaveURL(/stairs\/mirage-t-(?!s206)[^/]+$/); await page.waitForTimeout(500); await expect(page.locator('#pic'), 'the same tap opens nothing else').not.toHaveAttribute('open');
  // another place: its only lineup, or its list. The one with the most room around it
  await look(); const to = await page.evaluate(() => { const c = document.querySelector('#scene').getBoundingClientRect(), all = [...document.querySelectorAll('.mk-place.faint')].filter(e => e.style.visibility === 'visible').map(e => [e, e.getBoundingClientRect()]).map(([e, r]) => [e, r.left + r.width / 2, r.top + r.height / 2]); const gap = ([e, x, y]) => Math.min(scene._.beside([x - c.left, y - c.top]), ...all.map(([o, u, v]) => o === e ? 99 : Math.hypot(u - x, v - y))), q = all.filter(([e, x, y]) => x > 20 && x < c.right - 20 && e.contains(document.elementFromPoint(x, y))).sort((a, b) => gap(b) - gap(a))[0]; return {key:q[0].dataset.key, p:[q[1], q[2]], only:(l => l.length === 1 ? l[0].id : null)(places().find(g => g.key === q[0].dataset.key).ls)}; });
  await press(to.p); await expect(page).toHaveURL(new RegExp(to.key + (to.only ? '/' + to.only : '') + '$'));
});
test('the flat map has the faint spots too', async ({ page }) => {
  await page.addInitScript(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t, ...a) { return t === 'webgl2' ? null : g.call(this, t, ...a); }; });
  await open(page, 'mirage/t/lineups/stairs/mirage-t-s206'); await expect(page.locator('#flat .pin.faint').first()).toBeAttached(); const n = page.locator('#flat .nade.faint').last(), id = await n.getAttribute('data-l'); await n.dispatchEvent('click'); await expect(page).toHaveURL(new RegExp(id + '$'));
  const k = page.locator('#flat .pin.faint').first(), key = await k.getAttribute('data-place'); await k.dispatchEvent('click'); await expect(page).toHaveURL(new RegExp('lineups/' + key));
});
test('a double click on the map opens a place or steps out once, not twice', async ({ page }) => {
  await open(page, 'mirage/t/lineups/catwalk-entrance/mirage-t-s296'); test.skip(page.viewportSize().width < 700, 'a double tap zooms'); await page.waitForTimeout(1500);
  await page.evaluate(() => document.querySelector('#scene').addEventListener('pointerup', () => { const t = performance.now(); while (performance.now() - t < 700); })); // also on a page so busy that it hears of the second click much later
  await page.mouse.dblclick(...await bare(page)); await page.waitForTimeout(600); await expect(page).toHaveURL(/lineups\/catwalk-entrance$/);
});
test('Back keeps the search, Forward and reload keep the lineup', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); await page.locator('#q').fill('flash'); await expect.poll(async () => (await state(page)).q).toBe('flash'); await page.waitForTimeout(400); const n = await page.locator('.row').count();
  await press(page, '.group:nth-child(2) .row'); await expect(page).toHaveURL(/-t-/); const id = await last(page);
  await page.goBack(); await back(page, id); expect((await state(page)).q).toBe('flash'); expect(await page.locator('.row').count()).toBe(n);
  await page.goForward(); await expect(page).toHaveURL(new RegExp(id + '$')); await page.reload(); await settled(page); await expect(page).toHaveURL(new RegExp(id + '$'));
});
test('positions are listed most used first', async ({ page }) => {
  await open(page, 'inferno/t/positions/all');
  const used = await page.evaluate(() => S().pos.map(p => p.used)); expect(used.length).toBe(11); expect(used).toEqual([...used].sort((a, b) => b - a)); await expect(page.locator('[data-by=used]')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.heads span')).toHaveText(['Used', 'Won']); const column = async n => (await page.locator(`.rank .v:nth-of-type(${n})`).allTextContents()).map(parseFloat); expect([await column(2), await column(3)]).toEqual(await page.evaluate(() => ['used', 'win'].map(k => S().pos.map(p => Math.round(p[k] * 100))))); // how many rounds it is used in, and how many of those are won
});
test('positions can be ordered by rounds won, and few rounds count for less', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const names = () => page.locator('.rank b').allTextContents(), used = await names(); await press(page, '[data-by=won]'); await expect(page.locator('[data-by=won]')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.heads span')).toHaveText(['Won', 'Used']); await expect(page.locator('.held h2').first().locator('span')).toHaveText(['Won', 'Used']); await expect(page.locator('.sh')).toContainText('luck'); const won = await names(); expect(won).not.toEqual(used); expect([...won].sort()).toEqual([...used].sort());
  const column = async n => (await page.locator(`.rank .v:nth-of-type(${n})`).allTextContents()).map(parseFloat); expect([await column(2), await column(3)]).toEqual(await page.evaluate(() => ['win', 'used'].map(k => ranking().map(i => Math.round(S().pos[i][k] * 100))))); const first = await column(2); expect(first[0]).toBeGreaterThan(first.at(-1) + 5);
  const [few, many] = await page.evaluate(() => [{win:.8, ci:.4}, {win:.6, ci:.03}].map(q => lift(q, .5))); expect(few).toBeLessThan(many); // four rounds out of five prove less than 600 out of 1,000
});
test('positions can be ordered by kills', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const names = () => page.locator('.rank b').allTextContents(), best = await names();
  await press(page, '[data-by=kills]'); await expect(page.locator('[data-by=kills]')).toHaveAttribute('aria-pressed', 'true');
  const n = (await page.locator('.rank .v:nth-of-type(2)').allTextContents()).map(parseFloat), kills = await names(); expect(n.length).toBe(await page.evaluate(() => D.maps.de_mirage.sides.ct.pos.length)); expect(n).toEqual([...n].sort((a, b) => b - a)); expect(kills).not.toEqual(best); expect([...kills].sort()).toEqual([...best].sort());
  await expect(page.locator('.heads span')).toHaveText(['Kills', 'Used']); await expect(page.locator('.held h2').first().locator('span')).toHaveText(['Kills', 'Used']); const nums = async s => (await page.locator(s).allTextContents()).map(parseFloat);
  expect(await nums('.rank .v:nth-of-type(3)')).toEqual(await page.evaluate(() => ranking().map(i => Math.round(S().pos[i].used * 100)))); const dots = await nums('.held:first-of-type li .v:nth-of-type(1)'); expect(dots.length).toBeGreaterThan(0); expect(dots).toEqual([...dots].sort((a, b) => b - a)); // the dots below follow the same order
  await press(page, '.ranks li:nth-child(2) .rank'); await expect(page.locator('h1')).toHaveText(kills[1]); await press(page, '[aria-label="Next position"]'); await expect(page.locator('h1')).toHaveText(kills[2]);
  await press(page, '[data-pos]'); await press(page, '[data-by=used]'); expect(await names()).toEqual(best);
});
test('a bar shows how each number of a position compares with the typical one', async ({ page }) => {
  await open(page, 'mirage/t'); await press(page, '.rank'); await expect(page.locator('.stats')).toBeVisible();
  const line = await page.locator('.stats .vs').evaluateAll(es => es.map(e => { const r = e.getBoundingClientRect(); return Math.round(r.left + r.width / 2); })); expect(line.length).toBeGreaterThan(5); expect(new Set(line).size).toBe(1); // one typical line down the whole list
  // side, colour and length follow the numbers, on every position of every map and buy
  expect(await page.evaluate(() => { const bad = []; for (const map of Object.keys(MAPS)) for (const side of ['t', 'ct']) for (const buy of Object.keys(BUYS)) { Object.assign(st, {map, side, buy}); for (const p of S().pos) { const e = document.createElement('div'); e.innerHTML = factsHTML(p); for (const v of e.querySelectorAll('.vs')) { const dd = v.parentNode, name = dd.previousSibling.textContent, here = parseFloat(dd.lastChild.textContent), typical = parseFloat(v.title.split(', ')[1]), c = v.classList, w = parseFloat(v.style.getPropertyValue('--w'));
    if (!(w >= 0 && w <= 50) || !/Clock/.test(name) && here !== typical && here > typical !== c.contains('up') || c.contains('good') && !c.contains('up') || c.contains('bad') && !c.contains('down') || c.contains('luck') !== v.title.startsWith('Close') || /^(Earlier|Later)/.test(v.title) && v.title.startsWith('Earlier') !== c.contains('up')) bad.push([map, side, buy, p.c, name, v.title, w]); } if (/NaN|undefined|Infinity/.test(e.innerHTML)) bad.push([map, side, buy, p.c]); }
    for (const [of, name] of [[p => p.surv, 'Survive the round'], [p => p.kd, 'Kills per death']]) { const ps = S().pos, width = p => { const e = document.createElement('div'); e.innerHTML = factsHTML(p); return parseFloat([...e.querySelectorAll('dt')].find(d => d.textContent === name).nextSibling.firstChild.style.getPropertyValue('--w')); }; for (const pick of [Math.min, Math.max]) { const end = ps.find(p => of(p) === pick(...ps.map(of))); if (width(end) !== 50) bad.push([map, side, buy, end.c, name, 'is at an end, so its half is full', width(end)]); } } } return bad; })).toEqual([]);
});
test('the numbers of a lineup have the same bars, against others of its kind', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); await press(page, '.row'); await expect(page.locator('.strip .vs').first()).toBeAttached(); expect(await page.locator('.strip .vs').count()).toBeGreaterThan(2);
  if (page.viewportSize().width >= 1100) for (const width of [1280, 1366, 1440, 1536, 1920]) { await page.setViewportSize({width, height:900}); expect(await page.locator('.strip .facts').evaluate(e => e.lastElementChild.offsetTop - e.firstElementChild.offsetTop), `one line at ${width}, none cut off`).toBe(0); }
  expect(await page.evaluate(() => { const bad = []; for (const map of Object.keys(MAPS)) for (const buy of Object.keys(BUYS)) { Object.assign(st, {map, buy, view:'lineups', pos:null}); for (const l of lineups()) { st.side = l.side; const e = document.createElement('div'); e.innerHTML = lineupFacts(l); if (/NaN|undefined|Infinity/.test(e.innerHTML)) bad.push([l.id, buy, e.textContent]);
    for (const v of e.querySelectorAll('.good, .bad')) if (parseFloat(v.parentNode.lastChild.textContent) > parseFloat(v.title.split(', ')[1]) !== v.classList.contains('good') && parseFloat(v.parentNode.lastChild.textContent) !== parseFloat(v.title.split(', ')[1])) bad.push([l.id, buy, v.title]); } } return bad.slice(0, 5); })).toEqual([]);
});
test('the setup shows who covers what, for CTs only', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); await press(page, '[data-by=setup]'); const [spots, areas] = await page.evaluate(() => { const ps = D.maps.de_mirage.sides.ct.pos, g = ps.map(p => [p.c, ...p.either].sort((a, b) => a - b).join()); return [ps.length, new Set(g).size]; }); await expect(page.locator('.jobs li')).toHaveCount(areas); await expect(page.locator('.jobs .rank')).toHaveCount(spots);
  const held = (await page.locator('.jobs li > .v').allTextContents()).map(parseFloat); expect(held).toEqual([...held].sort((a, b) => b - a));
  if (!await page.evaluate(() => flat)) { await expect(page.locator('.mk-join:not(.soft)')).toHaveCount(spots - areas); }
  await press(page, `.jobs .rank[data-p="${await page.evaluate(() => S().pos.findIndex(p => p.either.length))}"]`); await expect(page.locator('.why').first()).toContainText(/rarely (both|two at once)/); const other = page.locator('.why .link').first(), name = await other.textContent(); await press(page, '.why .link'); await expect(page.locator('h1')).toContainText(name);
  if (!await page.evaluate(() => flat)) await expect.poll(() => page.locator('.mk-position.dim').first().evaluate(e => +getComputedStyle(e).opacity)).toBeLessThan(.9);
  await press(page, '[data-side=t]'); await expect(page.locator('.ranks .rank').first()).toBeVisible(); await expect(page.locator('[data-by=setup]')).toHaveCount(0); await expect(page.locator('[data-by=used]')).toHaveAttribute('aria-pressed', 'true');
});
test('a T spot says whether it is played alone, as a pair or together', async ({ page }) => {
  await open(page, 'mirage/t/positions/all'); const i = await page.evaluate(() => S().pos.findIndex(p => crowd(p)?.[0] === 'alone')); expect(i).toBeGreaterThan(-1);
  await expect(page.locator(`.ranks .rank[data-p="${i}"] .role`)).toContainText('Often alone'); await expect(page.locator('.key')).toContainText('Often alone');
  await press(page, `.ranks .rank[data-p="${i}"]`); await expect(page.locator('.why').first()).toContainText(/alone \d+% of the time, with one teammate \d+%, and with two or more \d+%/);
});
test('player colours mark the five CTs, and can be turned off', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const has3D = !await page.evaluate(() => flat); await expect(page.locator('.five li')).toHaveCount(5); if (has3D) await expect(page.locator('.mk-position.painted')).toHaveCount(await page.evaluate(() => S().pos.length));
  await press(page, '[data-paint=off]'); await expect(page.locator('.five')).toHaveCount(0); await expect(page.locator('.mk-position.painted')).toHaveCount(0); await press(page, '[data-paint=on]'); await expect(page.locator('.five li')).toHaveCount(5);
  await press(page, '[data-side=t]'); await expect(page.locator('[data-paint]')).toHaveCount(0);
});
test('held spots are quiet dots, and the list says how often each is used and won', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const n = await page.evaluate(() => S().holds.length), rows = page.locator('#slab [data-hold]'), has3D = !await page.evaluate(() => flat); await expect(rows).toHaveCount(n); await expect(page.locator(has3D ? '.mk-hold' : '.pin.dot')).toHaveCount(n);
  const shown = await rows.evaluateAll(es => es.map(e => [...e.querySelectorAll('.v')].map(v => parseFloat(v.textContent)))); expect(shown).toEqual(await rows.evaluateAll(es => es.map(e => { const h = S().holds[e.dataset.hold]; return [h.when === 'early' ? h.early : h.late, h.win].map(v => Math.round(v * 100)); })));
  await press(page, '[data-side=t]'); await expect(page.locator('.held h2').first()).toContainText('Before the plant'); await expect(page.locator('.held h2').nth(1)).toContainText('After planting A'); await press(page, '[data-buy=pistol]'); await expect(rows).toHaveCount(await page.evaluate(() => S().holds.length)); // each buy has its own
});
test('a held spot opens with its own numbers, like a position', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const rows = page.locator('#slab [data-hold]'), has3D = !await page.evaluate(() => flat), names = await rows.locator('b').allTextContents(); await press(page, '#slab .held li:nth-child(2) [data-hold]');
  await expect(page).toHaveURL(/positions\/h-(early|late)--?\d+_-?\d+$/); await expect(page.locator('h1')).toHaveText(names[1]); await expect(page.locator(has3D ? '.mk-hold.active .mk-label' : '.pin.dot.on text')).toHaveText(names[1]);
  for (const t of ['Rounds won', 'Kills per round', 'Kills per death', 'Survive the round', 'Rounds used in']) await expect(page.locator('.stats')).toContainText(t); await expect(page.locator('.group .row').first()).toBeVisible();
  const at = page.url(); await page.reload(); await settled(page); await expect(page.locator('h1')).toHaveText(names[1]); expect(page.url()).toBe(at); // the address leads back to it
  await press(page, '[aria-label="Next spot"]'); await expect(page.locator('h1')).toHaveText(names[2]); for (const n of [1, 0]) { await press(page, '[aria-label="Previous spot"]'); await expect(page.locator('h1')).toHaveText(names[n]); }
  await press(page, '[data-buy=half]'); await expect(page).toHaveURL(/ct\/half\/positions\/h-(early|late)/); await expect(page.locator('h1')).toHaveText(names[0]); await press(page, '[data-buy=full]'); await expect(page).toHaveURL(/ct\/positions\/h-(early|late)/); // it stays open where the other buy has it too
  await press(page, '.group .row'); await expect(page).toHaveURL(/positions\/h-(early|late)-.+\/mirage-ct-/); await expect(page.locator('[data-close]').first()).toContainText(names[0]); await press(page, '[data-close]'); await expect(page.locator('h1')).toHaveText(names[0]);
  await press(page, '[data-pos]'); await expect(page).toHaveURL(/positions\/all$/); await expect(rows.first()).toBeFocused(); await expect(page.locator('.mk-hold.active, .pin.dot.on')).toHaveCount(0);
  await rows.nth(1).click(); await press(page, '[data-view=lineups]'); await press(page, '[data-view=positions]'); await expect(page).toHaveURL(/positions\/all$/); // it does not come back by itself
});
test('a held spot shows the view usually held from it', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const i = await page.evaluate(() => S().holds.findIndex(h => h.views?.length)); expect(i).toBeGreaterThan(-1); const n = await page.evaluate(i => S().holds[i].views.length, i);
  await press(page, `#slab [data-hold="${i}"]`); const shots = page.locator('#slab .shot.sight'); await expect(shots).toHaveCount(n); await expect(page.locator('#slab .shot.sight + .cap').first()).toContainText(/% of the time/); await expect(shots.first().locator('img')).toHaveAttribute('src', /hold-ct-(early|late)-.+-view\.webp$/);
  const cross = s => s.evaluate(e => { const c = getComputedStyle(e, '::after'); return c.content !== 'none' && c.backgroundImage.includes('gradient') && c.width; });
  await page.evaluate(() => { document.documentElement.dataset.sight = 'reticle'; }); expect(await cross(shots.first())).toBe('15px'); // a gun's crosshair, even when lineups show the grenade reticle
  await shots.first().click(); await expect(page.locator('#pic')).toBeVisible(); expect(await cross(page.locator('#pic .shot'))).toBe('23px'); await page.keyboard.press('Escape');
});
test('the flat map has the held spots too, and a key press opens one', async ({ page }) => {
  await flatOnly(page); await open(page, 'mirage/ct/positions/all'); const dots = page.locator('.pin.dot'); await expect(dots).toHaveCount(await page.evaluate(() => S().holds.length));
  const name = await dots.first().getAttribute('aria-label'); await dots.first().focus(); await page.keyboard.press('Enter'); await expect(page.locator('.pin.dot.on text')).toHaveText(name); await expect(page.locator('h1')).toHaveText(name); await expect(page.locator('h1')).toBeFocused(); await expect(page.locator('#still')).not.toHaveClass(/on/);
});
test('positions go under the buttons and off the edge, and never just vanish', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  await page.evaluate(() => scene.zoom(1.9)); // some are now outside the part of the map that the page keeps free of buttons and panels: still drawn there, as long as they are on the map
  const under = () => page.evaluate(() => { const {W, H, pads:P} = scene._.rig, b = document.querySelector('#scene').getBoundingClientRect(); return [...document.querySelectorAll('.mk-position')].filter(e => e.style.visibility === 'visible').map(e => { const q = e.getBoundingClientRect(); return [q.x + q.width / 2 - b.x, q.y + q.height / 2 - b.y]; }).filter(([x, y]) => x < P.left - 4 || x > W - P.right + 4 || y < P.top - 6 || y > H - P.bottom + 6).length; });
  await expect.poll(under).toBeGreaterThan(0); await expect.poll(() => page.evaluate(() => [...document.querySelectorAll('.mk-join')].every(e => e.style.visibility === 'visible'))).toBe(true);
});
test('positions never hide each other', async ({ page }) => {
  await open(page, 'nuke/ct/positions/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  for (const [w, h, room] of [[1440, 900, true], [820, 1180, true], [390, 844, false]]) { await page.setViewportSize({width:w, height:h});
    const look = () => page.evaluate(() => [...document.querySelectorAll('.mk-position')].filter(e => e.style.visibility === 'visible').map(e => { const r = e.getBoundingClientRect(); return {mini:e.matches('.mini'), x:r.x + r.width / 2, y:r.y + r.height / 2, r:r.width / 2, see:+getComputedStyle(e).opacity}; }));
    const count = await page.evaluate(() => S().pos.length); await expect.poll(async () => { const all = await look(), big = all.filter(p => !p.mini), gap = Math.min(...big.flatMap((a, i) => big.slice(i + 1).map(b => Math.hypot(a.x - b.x, a.y - b.y) - a.r - b.r))); return all.length === count && gap > (room ? 5 : 0) && (room ? big.length === count : all.some(p => p.mini) && all.every(p => !p.mini || p.see < 1)); }, `${w} wide`).toBe(true); }
});
test('dashed lines: where an open CT spot sends help, and T spots played together', async ({ page }) => {
  await open(page, 'mirage/t/positions/all'); const has3D = !await page.evaluate(() => flat), lines = page.locator(has3D ? '.mk-join.soft' : '.join.soft'), n = await page.evaluate(() => S().links.length); expect(n).toBeGreaterThan(1); await expect(page.locator('.key')).toContainText('same time'); await expect(lines).toHaveCount(n);
  const [map, c, to_] = await page.evaluate(() => { for (const [m, o] of Object.entries(D.maps)) for (const [a, b, r] of o.sides.ct.links) if (r >= HELP) return [m.slice(3), a, b]; }); await to(page, `${map}/ct/positions/all`); await expect(lines).toHaveCount(0);
  await to(page, `${map}/ct/positions/c${c}`); await expect(lines).toHaveCount(await page.evaluate(c => S().links.filter(l => l[0] === c && l[2] >= HELP).length, c)); const why = page.locator('.why').last(); await expect(why).toContainText('help'); // only from the spot they leave
  const link = why.locator('.link').first(), name = await link.textContent(); await link.click(); await expect(page.locator('h1')).toHaveText(name); expect(await page.evaluate(() => P().c)).toBe(to_);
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
// each link loads the whole page, so they are shared over two tests
for (const [what, links] of [['by their place in an old list', [['mirage/ct/positions/3', 6], ['dust2/t/positions/1', 5], ['mirage/ct/2', 3], ['nuke/ct/positions/c7', 205]]], ['by a number the spot had before', [['nuke/ct/positions/c10', 208], ['nuke/ct/positions/c102', 208], ['ancient/ct/positions/c103', 209], ['overpass/t/positions/c106', 202]]]]) test(`old position links still open the spot they were made for, ${what}`, async ({ page }) => {
  for (const [link, c] of links) { await open(page, link); expect(await page.evaluate(() => P()?.c), link).toBe(c); await expect(page).toHaveURL(new RegExp(`positions/c${c}$`)); }
});
test('a lineup linked under a spot that is gone still opens', async ({ page }) => {
  await open(page, 'mirage/ct/positions/all'); const id = await page.evaluate(() => lineups('mirage').find(l => l.side === 'ct').id); await to(page, 'mirage/ct/eco/positions/99/' + id); expect(await page.evaluate(() => [st.view, st.id])).toEqual(['lineups', id]); // a lineup under a spot that is gone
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
  await open(page, 'mirage/t/lineups/all'); const q = page.locator('#q');
  for (const w of ['smokes', 'flashes', 'molly', 'flashbang', 'tspawn', 'windw', 'widnow', 'top mid smoke']) { await q.fill(w); await page.waitForTimeout(250); expect(await page.locator('.row').count(), w).toBeGreaterThan(0); }
  await q.fill('qqqq'); await expect(page.locator('.row')).toHaveCount(0); await q.fill('banana'); await expect(page.locator('.else button').first()).toContainText('Inferno');
  await press(page, '.else button'); await expect(page).toHaveURL(/inferno/); expect((await state(page)).q).toBe('banana'); await press(page, '.wipe'); await expect(q).toHaveValue('');
});
test('the skip link stays on the page you are on', async ({ page }) => {
  await open(page, 'inferno/ct/positions/3'); await page.locator('.skip').focus(); await page.keyboard.press('Enter'); await expect.poll(async () => (await state(page)).focus).toBe('H1'); await expect(page).toHaveURL(/inferno\/ct\/positions\/c\d+$/);
});
test('a map opens on its positions, and a link to lineups still opens lineups', async ({ page }) => {
  const on = async view => { await expect(page.locator(`[data-view=${view}]`)).toHaveAttribute('aria-pressed', 'true'); expect(await page.evaluate(() => st.view)).toBe(view); };
  await open(page, ''); await on('positions'); await expect(page.locator('.rank').first()).toBeVisible();
  for (const [link, view] of [['nuke/ct', 'positions'], ['nuke/ct/lineups', 'lineups'], ['nuke/ct/pistol', 'positions'], ['nuke/ct/pistol/lineups/all', 'lineups']]) { await to(page, link); await on(view); }
  await press(page, '#tray [data-m=inferno]'); await on('lineups'); await press(page, '.mark'); await on('positions'); await expect(page).toHaveURL(/mirage\/t\/positions\/all$/);
});
test('bad and odd links still open something', async ({ page }) => {
  await open(page, 'foo/bar/baz'); await expect(page.locator('h1')).toHaveText('Mirage'); await to(page, '%E0%A4%A'); await expect(page.locator('h1')).toBeVisible();
  const id = await page.evaluate(() => lineups('inferno').find(l => l.side === 't').id); await to(page, 'inferno/ct/lineups/all/' + id); expect(await page.evaluate(() => [st.side, st.id])).toEqual(['t', id]);
});
test('a map label opens its place and keeps focus', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); const l = page.locator('.mk-place').filter({visible:true}).first(); await expect(l).toBeVisible(); await l.focus(); const key = await page.evaluate(() => document.activeElement.dataset.key);
  await page.keyboard.press('Enter'); await expect(page).toHaveURL(new RegExp(key)); expect(await page.evaluate(() => document.activeElement.dataset.key)).toBe(key);
});
test('the map names only the place you open or look at', async ({ page }) => {
  await open(page, 'nuke/t/lineups/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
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
  await open(page, 'mirage/t/lineups/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
  const look = () => page.evaluate(() => { const at = Object.fromEntries(places().map(g => [g.key, g.ls])), out = {got:{}, want:{}};
    for (const e of document.querySelectorAll('.mk-place.mini')) { const ls = at[e.dataset.key]; if (!ls) continue; out.want[e.dataset.key] = Object.keys(TYPES).map(t => [t, ls.filter(l => l.type === t).length]).filter(k => k[1]).map(([t, n]) => t + (n > 1 ? n : '')).join(' ');
      out.got[e.dataset.key] = [...e.querySelectorAll('.mk-one')].filter(k => k.querySelector('path').getBoundingClientRect().width > 4).map(k => k.className.replace("mk-one mk-", "") + k.textContent).join(' '); }
    return out; });
  const all = await look(); expect(Object.keys(all.got).length).toBeGreaterThan(5); expect(all.got).toEqual(all.want);
  const inks = await page.evaluate(() => Object.keys(TYPES).map(t => getComputedStyle(document.querySelector(`.mk-${t} path`)).fill)); expect(new Set(inks).size, 'each type has its own colour').toBe(4);
  await press(page, '[data-type=smoke]'); await expect.poll(async () => { const {got, want} = await look(); return JSON.stringify(got) === JSON.stringify(want) && Object.values(got).every(v => /^smoke\d*$/.test(v)); }).toBe(true);
});
// where the shapes and counts of every small place really are
const shapes = page => page.evaluate(() => { const o = document.querySelector('#labels').getBoundingClientRect(); return [...document.querySelectorAll('.mk-place')].filter(e => e.style.visibility === 'visible').map(e => { const mini = e.matches('.mini'), m = mini && new DOMMatrix(e.parentNode.style.transform.replace(/ translate\(-50%.*/, ''));
  return {key:e.dataset.key, mini, spot:mini ? [m.e + o.left, m.f + o.top] : null, parts:(mini ? [...e.querySelectorAll('path, .mk-one b')] : [e]).map(q => { const r = q.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }), marks:[...e.querySelectorAll('.mk-one')].map(q => { const r = q.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })}; }); });
test('a small place is centred on its spot, and small on a phone', async ({ page }) => {
  await page.setViewportSize({ width:390, height:844 }); await open(page, 'mirage/t/lineups/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  await expect.poll(async () => (await shapes(page)).length).toBeGreaterThan(15);
  await expect.poll(async () => (await shapes(page)).filter(p => p.mini).map(p => { const x = [Math.min(...p.marks.map(r => r[0])), Math.max(...p.marks.map(r => r[2]))], y = [Math.min(...p.marks.map(r => r[1])), Math.max(...p.marks.map(r => r[3]))];
    return Math.hypot((x[0] + x[1]) / 2 - p.spot[0], (y[0] + y[1]) / 2 - p.spot[1]) > 1 || x[1] - x[0] > 32 || y[1] - y[0] > 24 ? p.key : ''; }).filter(Boolean)).toEqual([]);
});
test('small places never cover each other or a label', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect(page.locator('.mk-place.mini').first()).toBeAttached();
  for (const m of ['mirage', 'inferno', 'nuke']) { await to(page, m + '/t/lineups/all'); await expect.poll(async () => { const R = await shapes(page), over = (a, b) => a[0] < b[2] - .5 && a[2] > b[0] + .5 && a[1] < b[3] - .5 && a[3] > b[1] + .5;
    return R.flatMap((a, i) => R.slice(i + 1).filter(b => a.parts.some(p => b.parts.some(q => over(p, q)))).map(b => a.key + ' + ' + b.key)); }, m).toEqual([]); }
});
test('pressing a shape opens its own place, also where places crowd together', async ({ page }) => {
  await page.setViewportSize({ width:390, height:844 }); await open(page, 'mirage/t/lineups/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); await expect.poll(async () => (await shapes(page)).length).toBeGreaterThan(15); await standstill(page, 600);
  const wrong = await page.evaluate(() => { const out = [], real = go; let got; go = c => { got = c.place; };
    try { for (const e of [...document.querySelectorAll('.mk-place.mini')].filter(e => e.style.visibility === 'visible')) for (const p of e.querySelectorAll('path')) { const r = p.getBoundingClientRect(), x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2, hit = document.elementFromPoint(x, y)?.closest('.mk'); if (!hit) continue; got = null; hit.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, detail:1, clientX:x, clientY:y})); if (got !== e.dataset.key) out.push(`${e.dataset.key} gave ${got}`); } } finally { go = real; }
    return out; });
  expect(wrong).toEqual([]);
});
test('the floor returns after a lineup on the lower one', async ({ page }) => {
  await open(page, 'vertigo/t/lineups/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  const id = await page.evaluate(() => lineups().find(l => l.side === 't' && isLow(l.land[2]) && isLow(l.stand[2]) && under(...l.land))?.id); test.skip(!id, 'no such lineup in this data');
  await page.evaluate(id => go({id}), id); await expect.poll(() => page.evaluate(() => st.level)).toBe('lower'); await press(page, '[data-close]'); await expect.poll(() => page.evaluate(() => st.level)).toBe('upper');
});
test('the lineup reticle can be switched on, and stays on', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); await press(page, '.group:nth-child(2) .row'); await expect(page).toHaveURL(/-t-/);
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
test('a lineup shows where to stand, the aim, the steps and the clip without scrolling, and the clip plays by itself', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); const ids = await page.evaluate(() => { const s = [...document.querySelectorAll('.row')].map(e => LU(e.dataset.l)).filter(l => l.clip).sort((a, b) => ((b.where || '') + (b.aim || '')).length - ((a.where || '') + (a.aim || '')).length); return [s[0].id, s.at(-1).id]; });
  const inView = () => page.evaluate(() => ['stand', 'aim', 'throw'].flatMap(k => ['.shot', '.say'].map(s => `.s-${k} ${s}`)).filter(s => { const r = document.querySelector(s).getBoundingClientRect(); return r.top < 0 || r.bottom > innerHeight + 1 || r.width < 80; }));
  for (const id of ids) { await page.locator(`.row[data-l="${id}"]`).first().click(); await expect(page).toHaveURL(new RegExp(id)); await expect.poll(inView).toEqual([]); await page.goBack(); await expect(page).toHaveURL(/lineups\/all$/); await page.goForward(); await expect(page).toHaveURL(new RegExp(id)); await expect.poll(inView, 'after Back and Forward').toEqual([]); await page.goBack(); await expect(page).toHaveURL(/lineups\/all$/); }
  await page.evaluate(id => go({id}), ids[0]); const v = page.locator('.s-throw video'); expect(await v.evaluate(v => [v.autoplay, v.loop, v.muted])).toEqual([true, true, true]);
  if (await v.evaluate(v => !!v.canPlayType('video/mp4; codecs="avc1.42E01E"'))) await expect.poll(() => v.evaluate(v => !v.paused && v.currentTime > 0), {timeout:30_000}).toBe(true);
});
test('every step opens large on its own tab, and the arrow keys go through them', async ({ page }) => {
  await open(page); const id = await page.evaluate(() => lineups().find(l => l.standpic && l.groundpic && l.clip).id); await to(page, `mirage/${id.split('-')[1]}/lineups/all/${id}`); const on = page.locator('#pic [data-show][aria-pressed=true]');
  await page.locator('.s-throw .shot').click(); await expect(on).toHaveText('Throw'); await expect(page.locator('#pic video')).toHaveAttribute('src', new RegExp(id)); await page.keyboard.press('ArrowLeft'); await expect(on).toHaveText('Aim'); await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowRight'); await expect(on).toHaveText('Stand');
  await page.keyboard.press('Escape'); await expect(page.locator('#pic')).toBeHidden(); expect(await page.evaluate(() => st.id), 'the lineup stays open').toBe(id); await page.locator('.s-stand .inset').click(); await expect(on).toHaveText('Straight down');
});
for (const step of ['.s-stand .big', '.s-aim .big']) test(`the large picture of ${step.slice(3, -5)} closes with a tap on it, a tap beside it, the cross and Back, and the lineup stays`, async ({ page, hasTouch }) => {
  await open(page); const id = await page.evaluate(() => lineups().find(l => l.standpic && l.groundpic && l.clip).id); await to(page, `mirage/${id.split('-')[1]}/lineups/all/${id}`);
  const big = page.locator('#pic'), depth = await page.evaluate(() => history.length);
  const ways = {'a tap on it':() => big.locator('.shot img').click(), 'a tap beside it':() => page.mouse.click(4, 4), 'the cross':() => big.getByRole('button', {name:'Close'}).click(), 'Back':() => page.goBack()};
  for (const [way, leave] of Object.entries(ways)) { await page.locator(step).click(); await expect(big).toBeVisible(); await leave(); await expect(big, `${step}: ${way}`).toBeHidden(); expect(await page.evaluate(() => st.id), way).toBe(id); }
  if (step === '.s-aim .big') { await page.locator('.s-throw .big').click(); await expect(big.locator('video')).toBeVisible(); if (hasTouch) await big.locator('video').tap(); else await page.keyboard.press('Escape'); await expect(big).toBeHidden(); expect(await page.evaluate(() => st.id)).toBe(id); }
  expect(await page.evaluate(() => history.length), 'no steps pile up').toBeLessThanOrEqual(depth + 1);
});
test('tapping your spawn shows its throws, or says it has none', async ({ page }) => {
  await open(page, 'cache/t/lineups/all'); await press(page, '[data-spawn]'); await expect(page.locator('#found .row')).toHaveCount(0);
  const tap = async n => { const e = page.locator(`[data-sp="${n}"]`); await e.evaluate(e => e.scrollIntoView({block:'center'})); const b = await e.boundingBox(), at = [b.x + b.width / 2 + 4, b.y + b.height / 2 + 4]; await (page.viewportSize().width < 700 ? page.touchscreen.tap(...at) : page.mouse.click(...at)); await expect(e).toHaveAttribute('aria-pressed', 'true'); };
  const [has, none] = await page.evaluate(() => { const s = new Set(lineups().filter(l => l.side === 't' && l.spawn).map(l => l.spawn)), all = M().spawns.t.map((_, i) => i + 1); return [all.find(i => s.has(i)), all.find(i => !s.has(i)) ?? null]; });
  await tap(has); await expect(page.locator('#found .row').first()).toContainText('Hold W from spawn');
  if (none) { await tap(none); await expect(page.locator('#spawnsay')).toContainText('repeat a throw from this spawn'); await expect(page.locator('#found .row')).toHaveCount(0); }
});
test('molotovs that stop smokes can be listed on their own', async ({ page }) => {
  await open(page, 'cache/ct/lineups/all'); await press(page, '[data-block]'); await expect(page.locator('#found .row')).toHaveCount(1); await expect(page.locator('#found .row .ic.block')).toHaveCount(1);
});
test('a throw that needs an open door says so', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); await press(page, '.group:nth-child(2) .row'); await expect(page).toHaveURL(/-t-/); await expect(page.locator('#slab')).not.toContainText('swung away');
  await page.evaluate(() => { LU(st.id).doors = 'away'; drawSlab(); }); await expect(page.locator('#slab .note', {hasText:'swung away from you'})).toBeVisible();
});
test('inside another page it says what is open, and follows that page\'s light or dark', async ({ page }) => {
  await flatOnly(page); await page.route('**/holder.html', r => r.fulfill({contentType:'text/html', body:'<!doctype html><script>window.heard = []; onmessage = e => heard.push(e.data);</script><iframe src="/#mirage/t" style="width:1000px;height:600px"></iframe>'}));
  await page.goto('/holder.html'); const said = () => page.evaluate(() => heard.at(-1)), site = page.frameLocator('iframe'), go = h => page.evaluate(h => { document.querySelector('iframe').src = '/#' + h; }, h);
  await expect.poll(said).toEqual({book:1, at:'#mirage/t/positions/all', open:false, touched:false}); await expect(site.locator('.mark')).toBeHidden(); await expect(site.locator('[data-theme-to]')).toHaveCount(0);
  await go('nuke/ct/positions/1'); await expect.poll(said).toEqual({book:1, at:'#nuke/ct/positions/c0', open:true, touched:false});
  await page.evaluate(() => frames[0].postMessage({theme:'light', sky:[0, 90, 1000, 700]}, '*')); await expect(site.locator('html')).toHaveAttribute('data-theme', 'light'); await expect(site.locator('html')).toHaveAttribute('data-sun', 'ct');
  expect(await site.locator('html').evaluate(e => e.style.getPropertyValue('--sky-y')), 'the sky lines up').toBe('90px');
  await site.locator('h1').first().dispatchEvent('pointerdown'); await expect.poll(said).toMatchObject({touched:true});
});
test('inside another page the map is bigger, and shows you when that page knows where you are', async ({ page }) => {
  await page.route('**/holder.html', r => r.fulfill({contentType:'text/html', body:'<!doctype html><body style="margin:0"><iframe src="/#mirage/ct" style="width:1250px;height:580px;border:0"></iframe>'})); await page.setViewportSize({width:1280, height:620}); await page.goto('/holder.html'); const site = page.frames()[1];
  await expect.poll(() => site.evaluate(() => typeof pads === 'function' && (flat || loaded === st.map)).catch(() => false)).toBe(true); expect(await site.evaluate(() => { const p = pads(); return innerHeight - p.top - p.bottom; })).toBeGreaterThan(480);
  const say = me => page.evaluate(me => frames[0].postMessage({me}, '*'), me), you = site.locator('.mk-me, .you'), here = () => you.evaluate(e => e.getBoundingClientRect().x); await expect(you).toHaveCount(0);
  await say({map:'mirage', x:-900, y:-1000, z:null, yaw:30}); await expect(you).toBeVisible(); const was = await here(); await say({map:'mirage', x:0, y:-1000, z:null, yaw:null}); await expect.poll(async () => Math.abs(await here() - was)).toBeGreaterThan(20); // to the left or the right, as the map may open from any side
  for (const bad of [{map:'nuke', x:0, y:0}, {map:'mirage', x:'1', y:0}, {map:'toString', x:0, y:0}, null]) { await say({map:'mirage', x:0, y:-1000}); await expect(you).toHaveCount(1); await say(bad); await expect(you).toHaveCount(0); }
});
test('inside another page the map shows what that page marks, and a light that runs over the floor from there', async ({ page }) => {
  await page.route('**/holder.html', r => r.fulfill({contentType:'text/html', body:'<!doctype html><body style="margin:0"><iframe src="/#mirage/ct" style="width:1250px;height:580px;border:0"></iframe>'})); await page.setViewportSize({width:1280, height:620}); await page.goto('/holder.html'); const site = page.frames()[1];
  await expect.poll(() => site.evaluate(() => typeof pads === 'function' && (flat || loaded === st.map)).catch(() => false)).toBe(true); await expect(site.locator('#wait')).toHaveText('', {timeout:60_000});
  const say = (list, light, map = 'mirage') => page.evaluate(([list, light, map]) => { // a square floor of 20 by 20 pieces, lit from its middle at 250 units a second
    const n = 21, corners = new Int16Array(n * n * 3), when = new Float32Array(n * n), T = []; for (let i = 0; i < n * n; i++) { const x = i % n * 100 - 1000, y = Math.floor(i / n) * 100 - 1000; corners.set([x - 500, y - 600, -160], i * 3); when[i] = Math.hypot(x, y) / 250; if (i % n < n - 1 && i < n * (n - 1)) T.push(i, i + 1, i + n, i + 1, i + n + 1, i + n); }
    frames[0].postMessage({marks:{map, list}, light:light && {map, at:Date.now() - 1000, corners, triangles:light === 'bad' ? new Uint16Array(3).fill(9999) : new Uint16Array(T), when, born:new Float32Array(n * n)}}, '*'); }, [list, light, map]);
  const lit = () => site.evaluate(() => flat ? !!document.querySelector('#flat .lit').getAttribute('href') && light != null : scene._.st.scene.getObjectByName('spread').visible), all = site.locator('.mk-seen, .mk-lost, .mk-old, .who');
  expect(await lit()).toBe(false); await say([{x:-400, y:-600, state:'seen'}, {x:-500, y:-600, state:'lost'}, {x:0, y:-700, state:'old'}], true); await expect(all).toHaveCount(3); await expect(site.locator('.mk-lost, .who.lost')).toBeVisible(); await expect.poll(lit).toBe(true);
  await say([{x:'1', y:0, state:'seen'}, {x:0, y:0, state:'toString'}, null], 'bad'); await expect(all).toHaveCount(0); expect(await lit(), 'a floor that does not fit together').toBe(false);
  await say([{x:0, y:0, state:'seen'}], true, 'nuke'); await expect(all, 'another map').toHaveCount(0); expect(await lit()).toBe(false); await say([], null); await expect(all).toHaveCount(0);
});
test('a map point that grows stays the size of its words', async ({ page }) => {
  await open(page, 'mirage/t/lineups/all'); expect(await page.locator('#labels .mk').evaluateAll(all => Math.max(...all.map(e => { e.classList.remove('mini'); e.classList.add('big'); return e.offsetWidth; })))).toBeLessThan(320);
});
test('the callout under the mouse is named, also when the map moves under it', async ({ page }) => {
  await open(page, 'mirage/t'); test.skip(page.viewportSize().width < 700 || await page.evaluate(() => flat), 'for a mouse on the 3D map'); await page.waitForTimeout(1500);
  const box = page.locator('#callout'), at = (x, y, z) => page.evaluate(p => { const q = scene._.M.toWorld(...p), s = scene._.rig.project(q, q.clone()), r = document.querySelector('#scene').getBoundingClientRect(); return [s.x + r.left, s.y + r.top]; }, [x, y, z]);
  await expect(box).not.toHaveClass(/on/);
  for (const [name, ...p] of [['A site', -300, -2000, -170], ['B site', -2050, 250, -160], ['T spawn', 1250, -200, -165]]) { await page.mouse.move(...await at(...p)); await expect(box).toHaveText(name); await expect(box).toHaveClass(/on/); }
  await page.mouse.move(...await at(-656, -432, -162)); await expect(box.locator('i')).toHaveText('Cat'); // the other name players use
  await page.locator('[data-cam=top]').click(); await page.waitForTimeout(1500); await expect(box).not.toHaveClass(/on/); // on the buttons there is no ground
  const over = await page.evaluate(() => { const c = document.querySelector('#callout').getBoundingClientRect(); return [...document.querySelectorAll('#tools > *')].some(e => { const r = e.getBoundingClientRect(); return r.left < c.right && r.right > c.left && r.top < c.bottom && r.bottom > c.top; }); }); expect(over, 'covers the buttons').toBe(false);
  await page.mouse.move(...await at(-300, -2000, -170)); await expect(box).toHaveText('A site'); await page.evaluate(() => { location.hash = 'dust2/t'; }); await settled(page); await expect(box).toHaveText('Blue'); await expect(box).toHaveClass(/on/); // what lies there on the other map
});
for (const kind of ['3D', 'flat']) test(`callouts are written on the map once you ask for them (${kind})`, async ({ page }) => {
  if (kind === 'flat') await page.addInitScript(() => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t, ...a) { return t === 'webgl2' ? null : g.call(this, t, ...a); }; });
  await open(page, 'mirage/t'); test.skip(kind === '3D' && await page.evaluate(() => flat), 'no 3D in this browser here'); const names = page.locator(kind === 'flat' ? '#flat .said' : '.nm .on'), b = page.locator('[data-callouts]');
  await expect(b).toHaveAttribute('aria-pressed', 'false'); expect(await names.count()).toBe(0);
  await b.click(); await expect(b).toHaveAttribute('aria-pressed', 'true'); await expect.poll(() => names.count()).toBeGreaterThan(5);
  const hit = await names.evaluateAll(a => { const r = a.map(e => e.getBoundingClientRect()); return r.some((p, i) => r.slice(0, i).some(q => p.left < q.right - 1 && p.right > q.left + 1 && p.top < q.bottom - 1 && p.bottom > q.top + 1)); }); if (kind === '3D') expect(hit, 'two names overlap').toBe(false);
  await page.reload(); await settled(page); await expect(b).toHaveAttribute('aria-pressed', 'true'); await expect.poll(() => names.count()).toBeGreaterThan(5); // it is remembered
  await b.click(); await expect.poll(() => names.count()).toBe(0);
});

test('a spot often held with an AWP has a small rifle in the colours of who has it, clear of the number, on full buys only', async ({ page }) => {
  await open(page, 'inferno/ct/positions/all'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); const guns = page.locator('.mk-gun > svg'), want = await page.evaluate(() => S().pos.filter(p => p.awp).length);
  expect(want).toBeGreaterThan(0); await expect(guns).toHaveCount(want); await expect(page.locator('.key')).toContainText('Often held with an AWP, in the colour of who has it');
  expect(await page.locator('.mk-position:has(.mk-gun)').first().getAttribute('aria-label')).toContain('often held with an AWP');
  const look = () => page.evaluate(() => [...document.querySelectorAll('.mk-position:not(.mini) .mk-gun')].map(e => {
    const mk = e.closest('.mk'), svg = e.firstChild, n = mk.querySelector('.mk-n'), r = mk.getBoundingClientRect(), g = svg.getBoundingClientRect(), t = document.createRange(), css = getComputedStyle(e), near = a => ((a % 360) + 540) % 360 - 180, deg = 180 / Math.PI; t.selectNodeContents(n);
    const x = g.left + g.width / 2 - r.left - r.width / 2, y = g.top + g.height / 2 - r.top - r.height / 2, at = Math.atan2(y, x) * deg + 90, far = Math.hypot(x, y), w = parseFloat(css.getPropertyValue('--w')), m = new DOMMatrix(getComputedStyle(svg).transform), turn = Math.atan2(m.b, m.a) * deg, up = Math.sign(m.a * m.d - m.b * m.c), c = Math.cos(turn / deg), s = Math.sin(turn / deg);
    const text = [t.getBoundingClientRect().width / 2, parseFloat(getComputedStyle(n).fontSize) * .36]; let hits = 0; for (let u = -.5; u <= .5; u += .05) for (const v of [-.159, 0, .159]) { const px = x + (u * c - v * s) * w, py = y + (u * s + v * c) * w; if (Math.abs(px) < text[0] && Math.abs(py) < text[1]) hits++; } // the rifle's box against the digits
    const paint = mk.querySelector('.mk-paint').style.background, from = +(paint.match(/from ([-\d.]+)deg/)?.[1] ?? 0), arcs = [...paint.matchAll(/var\(--p(-?\d)\) ([\d.]+)deg ([\d.]+)deg/g)].map(q => [+q[1], from + +q[2] - 5, from + +q[3] + 5]);
    const parts = [...svg.querySelectorAll('.cut path')].map(p => +p.style.fill.match(/--p(-?\d)/)[1]), cut = parts.length > 1 ? parseFloat(svg.querySelectorAll('.cut path')[1].getAttribute('d').slice(1)) / 88 : 1, p = S().pos[+mk.dataset.key], way = Math.abs(near(turn - at)) < 90 ? 1 : -1;
    let off = 0; if (parts.length > 1) { const split = at + way * Math.atan((cut - .5) * w / far) * deg, pair = [...parts].sort() + ''; off = Math.min(...arcs.map((q, i) => [q, arcs[(i + 1) % arcs.length]]).filter(([a, b]) => [a[0], b[0]].sort() + '' === pair).map(([a]) => Math.abs(near(split - a[2])))); } // how far the split is from where the ring changes colour
    else if (arcs.length) { const a = arcs.find(q => q[0] === parts[0]); off = Math.max(0, Math.abs(near(at - (a[1] + a[2]) / 2)) - (a[2] - a[1]) / 2); } // how far the rifle's middle is off its colour
    return {name:p.name, middle:far / (r.width / 2), hits, off, up:Math.sin(turn / deg) * 1, upright:Math.cos(turn / deg) * up, got:parts.length > 1 ? {[parts[0]]:+cut.toFixed(2), [parts[1]]:+(1 - cut).toFixed(2)} : {[parts[0]]:1}, want:Object.fromEntries(p.awp)}; }));
  let split = 0; const far = []; for (const map of ['inferno', 'overpass', 'dust2']) { // one colour and two, numbers of one digit and of two
    await to(page, map + '/ct/positions/all'); await page.waitForFunction(m => scene?._.M?.id === m, map, {timeout:60_000}); await settled(page); await standstill(page, 1500); await expect(page.locator('.mk-position:not(.mini) .mk-gun > svg').first()).toBeVisible(); // the old map is still up for a moment, and has rifles too
    await page.waitForFunction(() => [...document.querySelectorAll('.mk-position:not(.mini):has(.mk-gun)')].every(e => e.querySelector('.cut path') && e.querySelector('.mk-paint').style.background.includes('--p'))); // the ring and the rifle get their colours a frame after the marker appears
    const all = await look(); expect(all.length).toBeGreaterThan(0); for (const o of all) {
      expect(Object.keys(o.got), o.name).toEqual(Object.keys(o.want)); for (const k in o.want) expect(Math.abs(o.got[k] - o.want[k]), `${o.name}: their share of the rifle`).toBeLessThan(.02); if (Object.keys(o.got).length > 1) split++;
      expect(o.off, `${o.name}: on its colour, split where the ring is`).toBeLessThan(3); expect(o.hits, `${o.name}: the number stays clear`).toBe(0); expect(o.middle, 'more on the circle than off it').toBeLessThan(1.1); expect(o.up, `${o.name}: barrel up`).toBeLessThan(.25); expect(o.upright, `${o.name}: not upside down`).toBeGreaterThan(-.2); far.push(o.middle); }
  }
  expect(split, 'rifles shared by two').toBeGreaterThan(0); expect(Math.max(...far) - Math.min(...far), 'the same distance from the middle for every number').toBeLessThan(.04); // under half a pixel: Safari's engine rounds the rifle's height when it centres it
  await to(page, 'inferno/ct/eco/positions/all'); await expect(guns).toHaveCount(0); await expect(page.locator('.key')).not.toContainText('AWP');
});

test('the flat map shows the rifle on the same spots', async ({ page }) => {
  await flatOnly(page); await open(page, 'inferno/ct/positions/all'); const guns = page.locator('#flat .pin svg.awp'), want = await page.evaluate(() => S().pos.filter(p => p.awp).length);
  expect(want).toBeGreaterThan(0); await expect(guns).toHaveCount(want); await expect(guns.first()).toBeVisible(); await expect(page.locator('.key')).toContainText('Often held with an AWP');
  const off = await page.evaluate(() => [...document.querySelectorAll('#flat .pin:has(svg.awp)')].map(p => { const c = p.querySelector('circle').getBoundingClientRect(), g = p.querySelector('svg.awp path').getBoundingClientRect(); return [(g.left + g.width / 2 - c.left) / c.width - .5, (g.top + g.height / 2 - c.top) / c.height - .5]; }));
  for (const [x, y] of off) { expect(x).toBeGreaterThan(.1); expect(y).toBeGreaterThan(.1); expect(Math.hypot(x, y), 'on its circle').toBeLessThan(.55); }
  await to(page, 'inferno/ct/eco/positions/all'); await expect(guns).toHaveCount(0);
});
