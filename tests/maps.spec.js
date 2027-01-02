// Every model loads and is really drawn
import { test, expect, MAPS, open, to } from './page.js';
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
// Tablets and phones look the light up instead of working it out in every frame (pipeline/scene/README.md, the fast path). It has to look the same.
test.describe('on a touch screen', () => {
  const soft = !!(process.env.CI || process.env.SOFT); // without a graphics card every pixel counts twice over here, so fewer of them
  test.use({hasTouch:true, isMobile:true, viewport:soft ? {width:800, height:420} : {width:1000, height:640}});
  for (const map of MAPS) test(`${map} with stored light`, async ({ page }) => { test.setTimeout(180_000);
    const warned = []; page.on('console', m => /THREE|WebGL|GL_/.test(m.text()) && m.type() === 'error' && warned.push(m.text().slice(0, 300)));
    await page.addInitScript({path:'strict.js'});
    await open(page, map + '/t'); await expect(page.locator('#flat')).toBeHidden();
    expect(await page.evaluate('!!scene._.st.stored?.on && scene._.st.fast'), 'the stored light is on show').toBe(true);
    await page.addStyleTag({content:'#labels,#tools,#still,.top,.tray{display:none!important}'}); const clip = soft ? {x:20, y:70, width:440, height:300} : {x:40, y:80, width:540, height:430};
    await page.waitForFunction('scene.info.idle', null, {timeout:60_000}); const look = async () => (await page.screenshot({clip})).toString('base64'), fast = await look();
    // the same view with the live light, in a second scene on top
    await page.evaluate(async m => { const c = scene._.st.R.domElement.cloneNode(), l = document.createElement('div'); c.id = 'live'; c.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;z-index:0'; document.querySelector('#scene').after(c);
      const live = Maquette.create({canvas:c, labels:l, theme:scene._.st.theme, reducedMotion:true, fast:false}); live.setPads({...scene._.rig.pads}); await live.loadMap(m); Object.assign(live._.rig.cur, scene._.rig.cur, {t:scene._.rig.cur.t.clone()}); Object.assign(live._.rig.goal, scene._.rig.goal, {t:scene._.rig.goal.t.clone()}); document.querySelector('#scene').style.visibility = 'hidden'; window.live = live; }, map);
    await page.waitForFunction('live.info.frames > 2 && live.info.idle', null, {timeout:60_000}); const real = await look(); if (process.env.KEEP) { const fs = await import('node:fs'); fs.writeFileSync(process.env.KEEP + map + '-a.png', Buffer.from(fast, 'base64')); fs.writeFileSync(process.env.KEEP + map + '-b.png', Buffer.from(real, 'base64')); }
    const off = await page.evaluate(async ([a, b]) => { // mean difference of blocks of 8 pixels: edges may differ by a hair, areas may not
      const px = async s => { const i = new Image(); i.src = 'data:image/png;base64,' + s; await i.decode(); const c = document.createElement('canvas'); c.width = i.width / 8 | 0; c.height = i.height / 8 | 0; const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(i, 0, 0, c.width, c.height); return g.getImageData(0, 0, c.width, c.height).data; };
      const p = await px(a), q = await px(b); let n = 0; for (let k = 0; k < p.length; k++) n += Math.abs(p[k] - q[k]); return n / (p.length * .75); }, [fast, real]);
    expect(off, 'difference from the live light, of 255').toBeLessThan(6); expect(warned).toEqual([]);
    const rules = await page.evaluate('__strict'); expect(rules.programs, 'shaders looked at').toBeGreaterThan(10); expect(rules.bad, 'a Mali chip refuses a shader whose halves disagree, and then the map is missing').toEqual([]);
  });
  // a graphics card that refuses the shader of the stored light must not leave an empty page
  test('a refused shader brings the other drawing', async ({ page }) => { test.setTimeout(120_000);
    await page.addInitScript(() => { const P = WebGL2RenderingContext.prototype, s = P.shaderSource; P.shaderSource = function (x, t) { return s.call(this, x, /void lightAt/.test(t) ? t + ' nonsense' : t); }; });
    await open(page, 'mirage/t'); await expect.poll(() => page.evaluate("typeof scene !== 'undefined' && !!scene?._.M && !scene._.st.fast").catch(() => false), {timeout:90_000}).toBe(true);
    await page.waitForFunction('scene.info.frames > 2', null, {timeout:60_000}); expect(await page.evaluate("JSON.parse(localStorage.getItem('stored-light-refused')).why")).toContain('nonsense');
  });
  // A OnePlus 13R stored no light at all, through a bug in its driver, and its maps were black
  test('light that comes out black brings the other drawing', async ({ page }) => { test.setTimeout(120_000);
    await page.addInitScript(() => { const P = WebGL2RenderingContext.prototype, s = P.shaderSource; P.shaderSource = function (x, t) { return s.call(this, x, t.replace('max(c * L * e, 1e-4)', 'vec3(1e-4)')); }; });
    await open(page, 'mirage/t'); await expect.poll(() => page.evaluate("typeof scene !== 'undefined' && !!scene?._.M && !scene._.st.fast").catch(() => false), {timeout:90_000}).toBe(true);
    await page.waitForFunction('scene.info.frames > 2', null, {timeout:60_000}); expect(await page.evaluate("JSON.parse(localStorage.getItem('stored-light-refused')).why")).toContain('black');
  });
  // A shader refused without a word may be a hiccup, as on a tablet whose screen went off: that counts for ten minutes, not for a day
  test('a shader refused for no reason is tried again soon', async ({ page }) => { test.setTimeout(120_000);
    await page.addInitScript(() => { const P = WebGL2RenderingContext.prototype, s = P.shaderSource; P.shaderSource = function (x, t) { return s.call(this, x, /void lightAt/.test(t) ? t + ' nonsense' : t); }; P.getShaderInfoLog = P.getProgramInfoLog = () => ''; });
    await open(page, 'mirage/t'); await expect.poll(() => page.evaluate("typeof scene !== 'undefined' && !!scene?._.M && !scene._.st.fast").catch(() => false), {timeout:90_000}).toBe(true);
    const r = await page.evaluate("JSON.parse(localStorage.getItem('stored-light-refused'))"), left = (r.at + 864e5 - Date.now()) / 6e4; expect(r.why).toBe('no reason given'); expect(left, 'minutes').toBeGreaterThan(0); expect(left).toBeLessThanOrEqual(10);
  });
  // A phone with a strong graphics card draws the light live, so the sun moves there; once it proved too slow it gets the stored light
  test('a strong phone has a moving sun, unless it was too slow', async ({ page }) => { test.setTimeout(180_000);
    await page.addInitScript(() => { const P = WebGL2RenderingContext.prototype, g = P.getParameter; P.getParameter = function (k) { return k === 0x9246 ? 'ANGLE (Qualcomm, Adreno (TM) 750, OpenGL ES 3.2)' : g.call(this, k); }; });
    await open(page, 'mirage/t'); await page.waitForFunction('scene?._.M && scene.info.frames > 2', null, {timeout:90_000}); expect(await page.evaluate('[scene._.st.fast, scene.sunny]')).toEqual([false, true]);
    await page.evaluate("localStorage.setItem('slow', Date.now())"); await page.reload(); await page.waitForFunction("typeof scene !== 'undefined' && scene?._.M && scene.info.frames > 2", null, {timeout:90_000}); expect(await page.evaluate('[scene._.st.fast, scene.sunny]')).toEqual([true, false]);
  });
  // The glow is added to a finished picture here. It once came out green on grey walls: red against green 1.1, where a computer shows 1.6
  test('candlelight is warm with stored light', async ({ page }) => { test.setTimeout(120_000); await page.emulateMedia({reducedMotion:'reduce'}); await open(page, 'ancient/t'); await page.addStyleTag({content:'#labels,#tools{visibility:hidden}'});
    const look = async on => { await page.evaluate(on => { const R = scene._.rig, t = scene._.M.toWorld(-1630, -54, 108.7); for (const m of Object.values(scene._.M.levels).flatMap(l => l.meshes)) if (/vS2/.test(m.material.fragmentShader)) m.visible = on; R.cur = {t, az:Math.PI / 2, el:.8, h:1.5, fov:30}; R.goal = {...R.cur, t:t.clone(), h:on ? 1.5002 : 1.5001}; scene.zoom(1.0001); }, on);
      await page.waitForTimeout(300); await page.waitForFunction('scene.info.idle', null, {timeout:60_000}); return (await page.screenshot({clip:{x:20, y:80, width:360, height:300}})).toString('base64'); };
    const [r, g, b] = await page.evaluate(async S => { const px = async s => { const i = new Image(); i.src = 'data:image/png;base64,' + s; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0); return x.getImageData(0, 0, c.width, c.height).data; };
      const [p, q] = await Promise.all(S.map(px)), a = [0, 0, 0]; for (let k = 0; k < p.length; k++) if (k % 4 < 3) a[k % 4] += q[k] - p[k]; return a; }, [await look(false), await look(true)]);
    expect(g).toBeGreaterThan(0); expect(r / g, 'red against green in the glow').toBeGreaterThan(1.3); expect(b / g, 'blue against green in the glow').toBeLessThan(.8);
  });
});
// Whatever goes wrong with the 3D, there is a map: first the other way of drawing, then the flat one. Each of these breaks it for real, in the browser's own graphics functions
test.describe('a map that cannot be drawn', () => {
  const isFlat = page => expect.poll(() => page.evaluate("typeof flat !== 'undefined' && flat && !scene").catch(() => false), {timeout:120_000}).toBe(true);
  const works = async page => { await expect(page.locator('#flat svg image')).toBeVisible(); await expect(page.locator('#scene')).toBeHidden(); expect(await page.locator('#flat .pin').count()).toBeGreaterThan(2); expect(await page.evaluate(() => { const i = new Image(); i.src = document.querySelector('#flat image').getAttribute('href'); return i.decode().then(() => i.naturalWidth); })).toBe(1024); };
  const nothing = () => { if (sessionStorage.getItem('fine')) return; for (const k of ['drawElements', 'drawElementsInstanced']) WebGL2RenderingContext.prototype[k] = () => {}; };
  const broken = () => { const P = WebGL2RenderingContext.prototype, s = P.shaderSource; P.shaderSource = function (x, t) { return s.call(this, x, t + '\nnot a shader'); }; };
  for (const [name, options, what] of [['a computer that draws nothing', {}, nothing], ['a phone that draws nothing', {hasTouch:true, isMobile:true, viewport:{width:412, height:840}}, nothing], ['a computer that refuses the shaders', {}, broken], ['a phone that refuses the shaders', {hasTouch:true, isMobile:true, viewport:{width:412, height:840}}, broken]]) test.describe(name, () => { test.use(options);
    test('gets the flat map', async ({ page }) => { test.setTimeout(180_000); await page.addInitScript(what); await open(page, 'mirage/t'); await isFlat(page); await works(page);
      await page.evaluate("location.hash = 'nuke/ct'"); await expect(page.locator('#flat image')).toHaveAttribute('href', /nuke/); await works(page);
      await page.evaluate("sessionStorage.setItem('fine', 1)"); await page.reload(); await isFlat(page); await works(page); // the next visit does not try again by itself
      if (what === nothing) { await page.locator('[data-try3d]').click(); await expect.poll(() => page.evaluate("typeof scene !== 'undefined' && !!scene?._.M && scene.info.frames > 2").catch(() => false), {timeout:90_000}).toBe(true); await page.waitForTimeout(1500); expect(await page.evaluate('flat')).toBe(false); }
    });
  });
  test('a computer that fails at live light gets the stored light', async ({ page }) => { test.setTimeout(180_000);
    await page.addInitScript(() => { const P = WebGL2RenderingContext.prototype, s = P.shaderSource; P.shaderSource = function (x, t) { return s.call(this, x, /#ifdef STORE/.test(t) && !/#define STORE/.test(t) && !(typeof scene !== 'undefined' && scene?._.st.fast) ? t + ' nonsense' : t); }; });
    await open(page, 'mirage/t'); await expect.poll(() => page.evaluate("typeof scene !== 'undefined' && !!scene?._.M && scene._.st.fast && scene.info.frames > 2").catch(() => false), {timeout:120_000}).toBe(true); expect(await page.evaluate("[flat, !!localStorage.getItem('live-light-refused')]")).toEqual([false, true]);
  });
  // the palest picture of a map there is: this one gets the closer look, and has to pass it
  test('a pale map is not taken for a missing one', async ({ browser, baseURL }) => { test.setTimeout(180_000); const ctx = await browser.newContext({baseURL, colorScheme:'light', hasTouch:true, isMobile:true, viewport:{width:412, height:840}}), page = await ctx.newPage(); await page.addInitScript(() => localStorage.setItem('theme', 'light'));
    await open(page, 'train/t'); await page.waitForFunction('scene?._.M && scene.info.frames > 5', null, {timeout:90_000}); await page.waitForTimeout(3000); expect(await page.evaluate("[flat, scene._.st.fast, localStorage.getItem('stored-light-refused'), document.documentElement.dataset.theme]")).toEqual([false, true, null, 'light']); await ctx.close();
  });
  test('a graphics card that stops brings the flat map, and one that comes back does not', async ({ page }) => { test.setTimeout(180_000); await open(page, 'mirage/t'); await page.waitForFunction('scene?._.M && scene.info.frames > 2', null, {timeout:60_000});
    await page.evaluate("(() => { const x = window.x = scene._.st.R.getContext().getExtension('WEBGL_lose_context'); x.loseContext(); setTimeout(() => x.restoreContext(), 700); })()"); await page.waitForTimeout(1500); await page.waitForFunction('scene?.info.frames > 2', null, {timeout:60_000}); await page.waitForTimeout(6500); expect(await page.evaluate('flat')).toBe(false);
    await page.evaluate('x.loseContext()'); await isFlat(page); await works(page); expect(await page.evaluate("localStorage.getItem('3d-failed')"), 'the next visit may try again').toBe(null);
  });
  test('a map that never gets ready brings the flat map', async ({ browser, baseURL }) => { test.setTimeout(180_000); const ctx = await browser.newContext({baseURL, hasTouch:true, isMobile:true, viewport:{width:412, height:840}}), page = await ctx.newPage(); await open(page, 'mirage/t'); await page.waitForFunction('scene?._.M', null, {timeout:60_000});
    await page.evaluate("scene._.st.stored.want = () => new Promise(() => {}); location.hash = 'dust2/t'"); await isFlat(page); await works(page); await ctx.close();
  });
});
// Green algae floats on the water of Ancient's T spawn. It was missing once, and the evening light turned what green there was amber: green against red .68 then, .82 with the algae and its own colour kept
for (const side of ['t', 'ct']) test(`the water at Ancient's T spawn is green on the ${side} side`, async ({ page }) => { test.setTimeout(120_000);
  await page.setViewportSize({width:900, height:600}); await page.emulateMedia({reducedMotion:'reduce'}); await open(page, 'ancient/' + side); await page.addStyleTag({content:'#labels,#tools,#still,.top,.tray{visibility:hidden!important}'});
  await page.evaluate(() => { const R = scene._.rig, t = scene._.M.toWorld(-450, -1740, -152); R.cur = {t, az:0, el:1.1, h:3, fov:30}; R.goal = {...R.cur, t:t.clone(), h:3.001}; dispatchEvent(new Event('focus')); scene.zoom(1.0001); });
  await page.waitForTimeout(1500); await page.waitForFunction('scene.info.idle', null, {timeout:60_000}); const b = await page.locator('#scene').boundingBox(), shot = await page.screenshot({clip:{x:b.x + 200, y:220, width:200, height:160}}); if (process.env.KEEP) (await import('node:fs')).writeFileSync(process.env.KEEP + 'algae-' + side + '.png', shot);
  const [r, g, u] = await page.evaluate(async s => { const i = new Image(); i.src = 'data:image/png;base64,' + s; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0); const d = x.getImageData(0, 0, c.width, c.height).data, a = [0, 0, 0]; for (let k = 0; k < d.length; k++) if (k % 4 < 3) a[k % 4] += d[k]; return a.map(v => v / (d.length / 4)); }, shot.toString('base64'));
  expect(g / r, 'green against red').toBeGreaterThan(side === 't' ? .73 : .9); expect(u / g, 'blue against green').toBeLessThan(side === 't' ? .79 : .83); // without the algae: .83 on T, .88 on CT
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
  await page.mouse.move(x, y); for (let i = 0; i < 3; i++) { await page.mouse.wheel(0, -240); await page.waitForTimeout(250); } await page.mouse.move(2, 2); await page.waitForTimeout(900); // a mouse left on a place has only that one named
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
// Candle flames lean a little. The light around them stands still: it once flashed, and that was ugly
test('candlelight on ancient does not flash', async ({ page }) => {
  const broken = []; page.on('console', m => m.type() === 'error' && /THREE/.test(m.text()) && broken.push(m.text().slice(0, 300)));
  test.setTimeout(180_000); await page.setViewportSize({width:480, height:520}); await page.emulateMedia({reducedMotion:'no-preference'}); await open(page, 'ancient/t');
  await page.evaluate(() => { const R = scene._.rig, t = scene._.M.toWorld(-1630, -54, 108.7); R.cur = {t, az:Math.PI / 2, el:.8, h:1.5, fov:30}; R.goal = {...R.cur, t:t.clone(), h:1.5002}; scene.zoom(1.0001); });
  await expect.poll(() => page.evaluate('scene.info.idle && scene.info.frames'), {timeout:110_000}).toBe(20);
  const r = await page.evaluate(() => { const q = scene._.st, c = document.querySelector('#scene'), o = document.createElement('canvas').getContext('2d', {willReadFrequently:true}), N = 150 * 150, lo = new Float32Array(N).fill(999), hi = new Float32Array(N); o.canvas.width = o.canvas.height = 150; q.split = true; let least = 1e9, most = 0;
    for (let i = 0; i < 14; i++) { for (let k = 0; k < 6; k++) { q.light.uTime.value += .037; q.moving(scene._.rig); } o.clearRect(0, 0, 150, 150); o.drawImage(c, 0, 0, 150, 150); const d = o.getImageData(0, 0, 150, 150).data; let sum = 0; for (let j = 0; j < N; j++) { const v = (d[j * 4] + d[j * 4 + 1] + d[j * 4 + 2]) / 3; sum += v; lo[j] = Math.min(lo[j], v); hi[j] = Math.max(hi[j], v); } least = Math.min(least, sum / N); most = Math.max(most, sum / N); }
    let n = 0; for (let j = 0; j < N; j++) n += hi[j] - lo[j] > 8; return {lit:most, swing:most - least, changing:n / N * 100}; });
  expect(broken).toEqual([]); expect(r.lit).toBeGreaterThan(5); expect(r.swing, 'brightness of the whole picture').toBeLessThan(.3); expect(r.changing, '% of the picture that changes').toBeGreaterThan(0); expect(r.changing, '% of the picture that changes').toBeLessThan(2);
});
// While a model is on its way its line drawing stands in, exactly where the model will be, and then makes room for it
const layers = page => page.evaluate(() => { const e = document.querySelector('#still'), s = document.querySelector('#stage').getBoundingClientRect(), p = pads(), i = e.children[0]; // where the drawing is against where the model will be
  return {off:Math.max(...[i.offsetLeft - p.left, i.offsetTop - p.top, s.width - i.offsetLeft - i.offsetWidth - p.right, s.height - i.offsetTop - i.offsetHeight - p.bottom].map(Math.abs)) < 1, of:[...e.children].map(i => /outlines\/(.*?)"?\)/.exec(i.style.backgroundImage)?.[1])}; });
const of = (map, look) => ({off:true, of:[0, 1, 2].map(n => `${map}.svg#${look}-${n}`)});
for (const [width, height] of [[1280, 720], [390, 844]]) test(`a line drawing stands in while a model loads at ${width} px`, async ({ page }) => {
  await page.setViewportSize({width, height}); let go; const held = new Promise(r => { go = r; }), still = page.locator('#still'); await page.route(/models\/(nuke|cache)/, async r => { await held; await r.continue(); });
  await page.goto('/#nuke/t', {waitUntil:'commit'}); await expect(page.locator('#wait')).toHaveText('Setting up Nuke'); await expect(still).toHaveClass(/\bon\b.*\bin\b/); expect(await layers(page)).toEqual(of('nuke', 't-dark'));
  await page.click('#sides [data-side=ct]'); await expect.poll(() => layers(page)).toEqual(of('nuke', 'ct-dark'));
  await page.click('[data-cam=top]'); await page.click('#tray [data-m=cache]'); await expect.poll(() => layers(page)).toEqual(of('cache-top', 'ct-dark'));
  go(); await expect(page.locator('#wait')).toHaveText('', {timeout:60_000}); await expect(still).not.toHaveClass(/\bon\b/); await expect(still).toHaveCSS('opacity', '0'); await expect(page.locator('.mk').first()).toBeAttached();
});
// for as long as both can be seen the map stands exactly in its drawing: turned to your side, from above, with a throw open, and when that is chosen while the map is still loading
for (const [name, link, turning, press, drawing] of [['the usual view', 'nuke/t', false, null, 'nuke.svg'], ['turned for T', 'dust2/t', true, null, 'dust2-t.svg'], ['turned for CT', 'inferno/ct', true, null, 'inferno-ct.svg'], ['turned while it loads', 'dust2/ct', false, '[data-turning]', 'dust2-ct.svg'], ['from above while it loads', 'nuke/t', false, '[data-cam=top]', 'nuke-top.svg'], ['a throw', 'mirage/t/lineups/all/ID', false, null, 'mirage.svg']]) test(`the map comes up inside its line drawing: ${name}`, async ({ page }) => {
  await page.emulateMedia({reducedMotion:'no-preference'}); await page.addInitScript(on => { if (location.protocol !== 'about:') localStorage.setItem('turning', on ? 'on' : 'off'); }, turning); let free, hash = link; const held = new Promise(r => { free = r; }); await page.route(/models\//, async r => { await held; await r.continue(); });
  if (hash.endsWith('ID')) { await page.goto('/#mirage/t/lineups/all', {waitUntil:'commit'}); await page.waitForFunction("typeof st !== 'undefined' && typeof scene !== 'undefined' && !!scene"); hash = hash.replace('ID', await page.evaluate('shown()[0].id')); await page.goto('about:blank'); }
  await page.goto('/#' + hash, {waitUntil:'commit'}); await expect(page.locator('#still')).toHaveClass(/\bon\b.*\bin\b/); await expect(page.locator('#tools [data-cam]').first()).toBeVisible(); if (press) await page.locator(press).click(); await expect.poll(async () => (await layers(page)).of[0]).toBe(drawing + (hash.includes('/ct') ? '#ct-dark-0' : '#t-dark-0')); await expect(page.locator('#still')).toHaveClass(/\bin\b/);
  // in every frame: where the outermost points of the model are, against where the drawing has them
  await page.evaluate(() => { window.seen = []; const e = document.querySelector('#still'), i = e.children[0], of = /outlines\/([^#"]+)/.exec(i.style.backgroundImage)[1]; fetch('assets/outlines/' + of).then(r => r.text()).then(t => { const box = /viewBox="([^"]+)"/.exec(t)[1].split(' ').map(Number), fill = of.includes('-top') ? .97 : .985;
    (function look() { const {M, rig} = scene._, o = +getComputedStyle(e).opacity; if (M && M.id === st.map && scene._.st.lit > .01 && o > .05) { const w = i.offsetWidth, h = i.offsetHeight, k = Math.min(w / box[2], h / box[3]), W = box[2] * k * fill, H = box[3] * k * fill, x = i.offsetLeft + (w - W) / 2, y = i.offsetTop + (h - H) / 2, q = M.hull.upper.map(v => rig.project(v, v.clone())), X = q.map(v => v.x), Y = q.map(v => v.y); seen.push(Math.max(Math.abs(Math.min(...X) - x), Math.abs(Math.max(...X) - x - W), Math.abs(Math.min(...Y) - y), Math.abs(Math.max(...Y) - y - H))); } requestAnimationFrame(look); })(); }); });
  free(); await expect(page.locator('#wait')).toHaveText('', {timeout:60_000}); await expect(page.locator('#still')).toHaveCSS('opacity', '0', {timeout:15_000}); const off = await page.evaluate('seen'); expect(off.length).toBeGreaterThan(0); expect(Math.max(...off), 'pixels beside the drawing').toBeLessThan(2);
});
// the drawing is fitted to the same outline as the model: made from another shape or view, its lines would stand beside the walls
for (const map of MAPS) test(`the drawings of ${map} have the shape of its model`, async ({ page }) => {
  await open(page, map + '/t'); for (const turn of ['', '-t', '-ct']) for (const view of ['3d', 'top']) { await page.evaluate(([v, t]) => { turning = !!t; scene.setView(v); scene.setFacing(turning ? T_SPAWN[st.map] + (t === '-t' ? 0 : 180) : null); }, [view, turn]); await page.waitForFunction(() => !scene._.tw.has('cam')); await page.waitForTimeout(100);
    const [model, drawing] = await page.evaluate(async ([top, turn]) => { const {rig, M} = scene._; rig.W = 1116; rig.H = 818; rig.pads = {left:108, right:108, top:79.2, bottom:79.2}; const c = rig.cur, k = rig.fit(M.hull.upper, {az:c.az, el:c.el, fov:top ? 4 : 23, fill:1, level:1}), keep = rig.cur; rig.cur = k; rig.jx = rig.jy = 0; rig.update();
      const p = M.hull.upper.map(v => v.clone().project(rig.cam)), span = (a, n) => (Math.max(...a) - Math.min(...a)) * n / 2; rig.cur = keep; scene.resize();
      const box = /viewBox="([^"]+)"/.exec(await (await fetch(`assets/outlines/${st.map}${top ? '-top' : ''}${turn}.svg`)).text())[1].split(' ').map(Number); return [span(p.map(v => v.x), 1116) / span(p.map(v => v.y), 818), box[2] / box[3]]; }, [view === 'top', turn]);
    expect(Math.abs(model / drawing - 1), `${view}${turn}: model ${model}, drawing ${drawing}. Run pipeline/scene/drawings.mjs`).toBeLessThan(.004); }
});
// "Turn to my side": your own spawn below, the enemy's above, half a turn for the other side and not a step further
test('the map turns to your side, only when asked', async ({ page }) => {
  await open(page, 'mirage/t'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here'); const turn = page.locator('[data-turning]'), deg = () => page.evaluate(() => Math.round(scene._.rig.cur.az * 180 / Math.PI)); await expect(turn).toHaveAttribute('aria-pressed', 'false');
  const from = await deg(); await page.locator('[data-side=ct]').click(); await page.waitForTimeout(600); expect(await deg()).toBe(from); await page.locator('[data-side=t]').click(); await turn.click(); await expect(turn).toHaveAttribute('aria-pressed', 'true');
  const rest = () => page.waitForFunction(() => { const r = scene._.rig; return !scene._.tw.has('cam') && Math.abs(r.cur.az - r.goal.az) < 1e-3; }, null, {timeout:30_000}), below = () => page.evaluate(() => { const at = s => { const p = MAQUETTE_PLAYERS.players.at[st.map][s]; return scene._.M.toWorld(...[0, 1, 2].map(i => p.reduce((a, q) => a + q[i], 0) / p.length)).clone().project(scene._.rig.cam).y; }; return at('t') - at('ct'); });
  await rest(); await expect.poll(below, 'T below on the T side').toBeLessThan(0); // asked again until the new view is drawn, which takes a slow machine a moment
  for (const s of ['ct', 't', 'ct']) { await page.evaluate(s => { const r = scene._.rig; window.way = 0; let was = r.cur.az; const see = () => { way += Math.abs(r.cur.az - was); was = r.cur.az; window.seeing = requestAnimationFrame(see); }; cancelAnimationFrame(window.seeing); see(); document.querySelector(`[data-side=${s}]`).click(); }, s); await rest(); const turned = () => page.evaluate(() => Math.round(way * 180 / Math.PI)); await expect.poll(turned, 'degrees turned').toBe(180); await page.waitForTimeout(400); expect(await turned(), 'degrees turned in all').toBe(180); await expect.poll(async () => await below() * (s === 't' ? -1 : 1), s + ' below').toBeGreaterThan(0); }
  await page.reload(); await open(page, 'mirage/t'); await expect(turn).toHaveAttribute('aria-pressed', 'true'); await turn.click(); await rest(); expect(((await deg() - from) % 360 + 360) % 360).toBe(0); await turn.click();
  for (const m of ['anubis', 'nuke']) for (const s of ['t', 'ct']) { await to(page, `${m}/${s}`); await rest(); expect(Math.abs(await deg() % 90), `${m} on ${s} stands level, though it opens at a slant`).toBe(0); await expect.poll(async () => await below() * (s === 't' ? -1 : 1), `${m}: ${s} below`).toBeGreaterThan(0); }
});
// A lineup and the view from above must not spin the map round to some other side
test('a lineup and the view from above keep the side a map opens on', async ({ page }) => {
  test.setTimeout(180_000); const rest = () => page.waitForFunction(() => { const r = scene._.rig; return !scene._.tw.has('cam') && Math.abs(r.cur.az - r.goal.az) < 1e-3; }, null, {timeout:30_000}), deg = () => page.evaluate(() => scene._.rig.cur.az * 180 / Math.PI), off = (a, b) => Math.abs(((a - b + 540) % 360 + 360) % 360 - 180);
  await open(page, 'mirage/t'); test.skip(await page.evaluate(() => flat), 'no 3D in this browser here');
  for (const m of ['mirage', 'ancient', 'dust2']) {
    await page.evaluate(m => go({...FRESH, map:m}), m); await page.waitForFunction(m => scene._.M?.id === m && scene._.st.lit > .99, m, {timeout:60_000}); await rest(); const home = await deg();
    for (const id of await page.evaluate(() => shown().slice(0, 4).map(l => l.id))) { await page.evaluate(id => go({id}), id); await page.waitForTimeout(150); await rest(); expect(off(await deg(), home), `${m} ${id}`).toBeLessThan(61); }
    await page.evaluate(() => go({id:null})); await rest(); await page.evaluate(() => scene.setView('top')); await page.waitForTimeout(150); await rest(); expect(off(await deg(), home), m + ' from above').toBeLessThan(46); await page.evaluate(() => scene.setView('3d')); await rest();
  }
});
test('every map has its own sun, and CT has it as long before noon as T after', async ({ page }) => {
  await open(page, 'nuke/t'); const all = await page.evaluate(() => Object.keys(DAY).map(m => ['t', 'ct'].map(s => lookFor(m, s, 'dark').sun))); expect(all.length).toBe(MAPS.length); for (const [t, ct] of all) { expect(ct[1]).toBeCloseTo(t[1], 6); expect(ct[0] - t[0]).toBeGreaterThan(70); } expect(new Set(all.map(String)).size).toBe(MAPS.length);
  await page.goto('/#mirage/ct'); await page.waitForFunction("scene._.M?.id === 'mirage' && scene._.st.lit > .99", null, {timeout:60_000}); expect(await page.evaluate(() => [scene._.st.az, scene._.st.el])).toEqual(await page.evaluate(() => lookFor('mirage', 'ct', root.dataset.theme).sun));
});
