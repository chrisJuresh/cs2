// window.Maquette: the 3D map behind the page. See README.md for the API.
import { Color, CustomBlending, NoBlending, Group, HalfFloatType, Matrix4, Mesh, PlaneGeometry, ShaderMaterial, SphereGeometry, Vector3, WebGLRenderTarget } from 'three';
import { sight } from './sight.js';
import { RAD, S, Tweens, clamp, ease, lerp, wrap } from './util.js';
import { DARK, Studio } from './studio.js';
import { Rig, attachInput, clone } from './camera.js';
import { attachTouch } from './touch.js';
import { HIDES, MOVES, buildModel, survey } from './model.js';
import { Spread } from './spread.js';
import { Arc, COL, Effect, Footprint, Marks, PM, Pins, RADIUS, markKind } from './throws.js';
import { Markers } from './markers.js';
import { Names } from './names.js';
import { addPlayers } from './players.js';
import { Panes } from './panes.js';
import * as X from './shaders.js';

const HOME = { az: 0, el: 53 * RAD, fov: 23 }, OWN = Object.fromEntries(Object.entries({ mirage: [180, 58], dust2: [-90, 58], inferno: [61, 58], nuke: [30, 58], ancient: [148, 58], anubis: [62, 56], cache: [-38, 58], overpass: [94, 58], train: [103, 58], vertigo: [140, 54] }).map(([m, [az, el]]) => [m, { ...HOME, az: az * RAD, el: el * RAD }])), // the side and the height each map is seen from when it opens, chosen by eye together with its sun (DAY in looks.js). Which way is up on the radar does not count: a radar turns with its player
  TOP = { az: 0, el: 90 * RAD, fov: 4 }, LIFT = 9;
const PICTURED = { W: 1116, H: 818, pads: { left: 108, right: 108, top: 79.2, bottom: 79.2 } }; // the window the line drawings were made in, see drawings.mjs
const base = (() => { const s = document.currentScript && document.currentScript.src; return s ? s.replace(/[^/]*([?#].*)?$/, '') : ''; })();

// too slow for live light (studio.js): for three days, as it may only have been busy
const wasSlow = () => { try { return Date.now() - +localStorage.getItem('slow') < 2592e5; } catch { return false; } };
// A graphics card that refuses one of the shaders for stored light would show no map at all, and one that gets the light wrong a black one. It gets the other way, and another try a day later, when a newer version may suit it.
const NOWHY = 'no reason given', REFUSED = 'stored-light-refused', LIVE = 'live-light-refused', refused = (way = REFUSED) => { try { const r = JSON.parse(localStorage.getItem(way)); return r && Date.now() - r.at < 864e5 ? r.why : ''; } catch { return ''; } };
// false when the browser keeps nothing: the page would load again and again
function refuse(why, ms = 864e5, way = REFUSED) { if (!refused(way)) try { localStorage.setItem(way, JSON.stringify({ at: Date.now() - 864e5 + ms, why })); } catch {} if (!refused(way)) return false; location.reload(); return true; }
// Phones that draw the light live at full speed, as a computer does, so the sun and every shadow move when you change sides. Only chips it was measured on, and newer ones of the same kind.
const STRONG = /Adreno[^0-9]*(7[4-9]\d|8\d\d)\b/;
const strong = () => { try { const g = document.createElement('canvas').getContext('webgl2'), x = g.getExtension('WEBGL_debug_renderer_info'), n = g.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : g.RENDERER); g.getExtension('WEBGL_lose_context')?.loseContext(); return STRONG.test(n); } catch { return false; } };
// fast: store the light and look it up (light.js). For anything you touch with a finger but those, and for whatever was too slow for the other way last time.
// panes: elements over the canvas that each show the map in a light of their own (panes.js).
function create({ canvas, labels, reducedMotion = false, theme, models, standCentre, panes, fast = !panes && (wasSlow() || !!refused(LIVE) || matchMedia('(pointer: coarse)').matches && !strong()) && !refused() } = {}) {
  const test = document.createElement('canvas').getContext('webgl2'); if (!test) throw new Error('WebGL2 is unavailable');
  test.getExtension('WEBGL_lose_context')?.loseContext();
  const st = new Studio(canvas, fast), stored = st.stored, tw = new Tweens(wake), rig = new Rig(tw), R = st.R; tw.instant = reducedMotion; rig.freeCentre = standCentre === 'free'; if (theme) st.retheme(theme)(1); if (panes) st.panes = new Panes(st, panes);
  if (!panes) R.debug.onShaderError = (gl, p, v, f) => { const why = [gl.getProgramInfoLog(p), gl.getShaderInfoLog(v), gl.getShaderInfoLog(f)].filter(Boolean).join(' ').trim().slice(0, 300) || NOWHY; console.error('This graphics card refuses a shader: ' + why); if (!gl.isContextLost()) fail(why); };
  if (fast) st.unlit = () => { if (R.getContext().isContextLost()) return; const why = 'the light came out black'; console.error('This graphics card stores no light: ' + why); fail(why); };
  const env = { fast, stored, finish: fast ? X.finish : f => f, renderer: R, u: st.u, defines: st.defines, aniso: st.aniso, white: st.white, pass: st.pass.bind(st), instDepth: st.instDepth, meshDepth: st.meshDepth, toWorld: (...a) => M.toWorld(...a), floorAt: (...a) => M.floorAt(...a), levelAt: (...a) => M.levelAt(...a) };
  const world = new Group(), fx = new Group(), fxCast = new Group(); st.scene.add(world, fx); st.casters.add(fxCast);
  const on = {}, cache = new Map(), loading = new Map();
  let looks = 0, lightTurn = 0; let M = null, token = 0, mapId = null, view = '3d', level = 'upper', arcs = [], throwSig = '', hot = null, sel = null, selArc = null, effect = null, foot = null, playing = false, standing = false, moved = false, userPose = null;
  let drawn = 0, late = 0, tired = 0, touched = 0, inView = true; // for what moves while the view rests
  let overlay = 0, alive = true, raf = 0, last = 0, lost = false, active = true, busyUntil = 0, stateSig = '', introDone = false, flight = null, hovered = null, markerTimer = 0;
  const marks = new Marks(env), pins = new Pins(env); spread = new Spread(env); fx.add(marks.mesh, pins.group, spread.mesh);
  const markers = new Markers(labels, (e, v) => emit(e, v)), names = new Names(labels); markers.onfonts = () => { names.measure(); wake(); };
  const ball = new Mesh(new SphereGeometry(1, 20, 14), new ShaderMaterial({ vertexShader: X.SOLID_VS, fragmentShader: env.finish(X.SOLID_FS), defines: { ...st.defines }, ...PM, uniforms: { ...st.light, uCol: { value: new Color() }, uCol2: { value: new Color() }, uA: { value: 1 }, uFlame: { value: 0 }, uGrowR: { value: 1 } } })); ball.visible = false; ball.frustumCulled = false; ball.renderOrder = 25; fx.add(ball);
  const sky = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({ vertexShader: X.FULL_VS, fragmentShader: env.finish(X.SKY_FS, false), ...PM, depthTest: false, depthWrite: false, uniforms: { uTop: st.u.top, uAir: st.light.uAir, uAirSun: st.light.uAirSun, uSun: st.light.uSun, uDisc: st.u.disc, uA: { value: 0 }, uInv: { value: new Matrix4() }, uEye: { value: new Vector3() } } })); sky.frustumCulled = false; sky.renderOrder = -1; st.scene.add(sky);
  const ballPos = new Vector3(), tmp = new Vector3();

  // This way of drawing does not work on this device. Each way makes room for the other; when both have failed `blind` tells the page, which has a flat map. keep: whether the next visit may skip the attempt too.
  // A page nobody looks at may get no graphics card at all (a tablet with its screen off), which says nothing about the card: it starts afresh once somebody does. A shader refused for no reason at all can be a hiccup too, so that counts for ten minutes only.
  let failed = false; function fail(why, keep = true) { if (failed || !alive || panes) return; failed = true; console.error('No 3D map: ' + why); if (document.hidden) return document.addEventListener('visibilitychange', () => location.reload(), { once: true });
    const odd = why === NOWHY; if (!(keep && !refused() && !refused(LIVE) && refuse(why, odd ? 6e5 : undefined, fast ? REFUSED : LIVE))) setTimeout(() => emit('blind', { why, keep })); }
  // Looks at every map in each light as soon as it is at rest, and again once the finest light is in. One bad look can be a hiccup, two in a row are not. Away from the whole map a single plain wall may fill the view, so there only pitch black counts.
  const seen = all => sight(canvas, rig.W, rig.H, (x, y) => { const p = surface(x, y); return !!p && M.topAt(p.x, p.z, level === 'lower') >= 0; }, all);
  // How much the map adds to the picture: draws it once without the map, and then again with it, all before the page shows any of it. 0 when the map is not there.
  function gap(v) { const o = M.all.filter(o => o.visible), draw = () => { st.n = 0; st.frame(rig, true); }; let u; for (const x of o) x.visible = false; try { draw(); u = seen(true); } finally { for (const x of o) x.visible = true; } draw(); return u && u.v.length === v.v.length ? u.v.reduce((a, b, i) => a + Math.abs(b - v.v[i]), 0) / u.v.length : 99; }
  let looked = '', bad = 0; function look3() { if (!M || failed || stored?.job && !stored.job.shown || st.lit < .99 || st.n < 2 || st.n >= st.frames || R.getContext().isContextLost()) return; const key = M.id + lookOf(st.theme).key + !!stored?.job; if (looked === key) return;
    const whole = !moved && !standing && view !== 'top', v = seen(whole), dark = v && v.mid < 2 && v.spread < 1.5, plain = v && !dark && whole && v.spread < PLAIN && gap(v) < 6;
    if (!dark && !plain) { looked = key; bad = 0; } else if (++bad === 2) fail(dark ? 'the map came out black' : 'the map did not appear'); }
  // A map that has all it needs, is not there yet and for half a minute got no further never will be. A slow device that still gets on with it has all the time it needs.
  function patience() { let n = 0, was = ''; const t = setInterval(() => { if (!alive) clearInterval(t); else { const at = [stored.job?.key, stored.job?.at, R.info.programs?.length, R.info.memory.textures, R.info.memory.geometries].join(); if (at !== was) { was = at; n = 0; } if (!document.hidden && !lost && ++n > 60) { clearInterval(t); fail('the map never got ready', false); } } }, 500); return () => clearInterval(t); }
  function emit(e, v) { for (const f of on[e] || []) try { f(v); } catch (x) { console.error(x); } }
  function state() { const s = { standing, playing, moved, view, level }, k = JSON.stringify(s); if (k !== stateSig) { stateSig = k; emit('state', s); } }
  function wake() { active = true; if (!raf && alive && !lost) { last = 0; raf = requestAnimationFrame(tick); } }

  // Water, leaves, rain and fire go on moving at rest, 30 times a second, but only while someone is looking: not behind another window
  // (such as the game itself), scrolled away, left alone for a few minutes, or on a machine that cannot keep up.
  const IDLE = 180000, moves = () => !!M && !panes && (spread.on || Object.values(M.levels).some(l => l.moves && (l.show ?? 1) > .004) || !!sel && (sel.type === 'smoke' || sel.type === 'molotov') && !!effect);
  const watched = () => !reducedMotion && !document.hidden && inView && late < 8 && tired < 3 && performance.now() - touched < IDLE && (window.parent !== window || document.hasFocus());
  function stir() { if (reducedMotion || raf || !alive || lost || !moves() || !watched()) return; if (!st.split) wake(); else { last = 0; raf = requestAnimationFrame(tick); } }
  const look = e => { if (e && e.type !== 'focus') touched = performance.now(); stir(); }, LOOKS = ['pointermove', 'pointerdown', 'keydown', 'wheel', 'focus']; touched = performance.now();
  for (const t of LOOKS) addEventListener(t, look, { passive: true, capture: t !== 'focus' }); document.addEventListener('visibilitychange', stir);
  const io = new IntersectionObserver(e => { inView = e[e.length - 1].isIntersecting; stir(); }); io.observe(canvas);

  /* ---- shaders ---- */
  // A tablet takes 10 to 60 ms for each shader, and the page stops dead when something is drawn with one that is not ready: in the middle of the first turn of a map, say.
  // So they are all handed over beforehand, and nobody asks after them until the graphics card has passed a mark set behind them. target: a picture they draw into, or none for the page itself.
  const passed = async () => { const gl = R.getContext(), mark = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0), t = performance.now(); gl.flush(); while (mark && alive && !gl.isContextLost() && performance.now() - t < 4000 && gl.getSyncParameter(mark, gl.SYNC_STATUS) !== gl.SIGNALED) await new Promise(r => setTimeout(r, 6)); if (mark) gl.deleteSync(mark); };
  function warm(list, target = null) { if (!fast || lost) return; const old = R.getRenderTarget(); R.setRenderTarget(target); R.compile({ traverse: f => { for (const o of list) o.traverse(f); }, traverseVisible() {} }, rig.cam, st.scene); R.setRenderTarget(old); }
  // The first time a shader is used three.js also asks for its messages and inputs, and each answer takes the page 5 to 9 ms to get. Asked here instead, one shader at a time.
  const asked = new WeakSet(); async function ready() { await passed(); for (const p of [...R.info.programs || []]) { if (!alive || lost) return; if (asked.has(p) || !R.info.programs.includes(p)) continue; asked.add(p); p.getUniforms(); p.getAttributes(); await new Promise(r => setTimeout(r)); } }
  const warmed = fast ? (() => { const a = new Arc({ id: '', type: 'smoke', path: [0, 0, 0, 64, 0, 32, 128, 0, 0], t: null }, { ...env, toWorld: (x, y, z, v = new Vector3()) => v.set(x, z, y) }), quads = st.quads(); warm([st.scene, a.group, ...quads.page]); warm([stored.floor, ...quads.picture], st.sh); return passed(); })() : null; // the arc stays: three.js throws away a shader nothing uses

  /* ---- framing ---- */
  let facing = null; // what should be at the bottom of the screen, as an angle like that of the camera; null: each map as it opens
  const QUARTER = Math.PI / 2, usual = () => M && OWN[M.id] || HOME, above = k => ({ ...TOP, az: Math.round(k.az / QUARTER) * QUARTER }); // from above a map stands square, on the side nearest to its usual one
  const turned = az => facing == null ? az : Math.round(facing / QUARTER) * QUARTER; // square to the map itself, not in quarters from its usual angle: a map that opens at a slant would stay slanted, with the spawn off to a corner
  const opening = () => { const own = view === 'top' ? above(usual()) : usual(); return { ...own, az: turned(own.az) }; };
  function framing() {
    const o = opening(), F = o.az;
    if (!M) return null;
    if (sel) {
      const p = selArc.pts, a = p[0], b = p[p.length - 1], r = RADIUS[sel.type] * S, pts = [...p];
      for (const [x, y, z] of [[r, 0, 0], [-r, 0, 0], [0, 0, r], [0, 0, -r], [0, r, 0]]) pts.push(new Vector3(b.x + x, b.y + y, b.z + z));
      pts.push(new Vector3(a.x, a.y - .7, a.z));
      if (view === 'top') return rig.fit(pts, { ...TOP, az: F, fill: .74, level: b.y, minH: 16 });
      // look across the flight where possible, without turning far from the usual side, and not from behind a wall
      const dir = Math.atan2(b.x - a.x, b.z - a.z) - F; let side = wrap(dir + Math.PI / 2); if (Math.abs(side) > Math.PI / 2) side = wrap(side + Math.PI);
      let best = -1e9, az = 0, el = 46 * RAD, seen = false;
      for (let i = -5; i <= 5 && !seen; i++) for (const e of [42, 56, 69]) if (!hidden(b, .8, F + i * 9 * RAD, e * RAD)) { seen = true; break; } // a landing no angle can show is best seen from above, not painted on an outer wall
      for (let i = -5; i <= 5; i++) for (const e of [42, 49, 56, 62, 69, 76]) { const A = i * 9 * RAD, E = e * RAD, hb = hidden(b, .8, F + A, E), v = -hidden(b, .2, F + A, E) * .5 - hb * .4 - (hb ? 1 : 0) - hidden(a, 0, F + A, E) * .3 - Math.abs(wrap(A - side)) * .9 - Math.abs(A) * .7 - (e - 42) * (seen ? .03 : -.06); if (v > best) { best = v; az = F + A; el = E; } }
      // either a clear close-up of the throw or the whole map with the throw on it, never a map that is only just cut off
      const near = rig.fit(pts, { az, el, fov: 25, fill: .7, level: (a.y + b.y) / 2, minH: 16 }), whole = rig.fit([...M.hull[M.levels[level] ? level : 'upper'], ...pts], { az, el, fov: 25, fill: .985, level: 1 });
      return near.h > whole.h * .66 ? whole : near;
    }
    const lv = M.levels[level] ? level : 'upper';
    return rig.fit(M.hull[lv], { ...o, fill: view === 'top' ? .97 : .985, level: 1 });
  }
  // How much of the sight line from the camera to a point is blocked by walls or the storey above: 0 to 6.
  function hidden(p, h, A, E) { let n = 0; for (let s = .2; s < 6; s += .2) { const f = M.topAt(p.x + Math.sin(A) * Math.cos(E) * s, p.z + Math.cos(A) * Math.cos(E) * s, level === 'lower'); if (f > p.y + h + Math.sin(E) * s) n++; } return Math.min(n, 6); }
  // framed for the room there will be, as the panel may still be changing width
  let hold = 0; const holding = () => Math.max(0, hold - performance.now()); // until then the line drawing of the map still shows, and the camera stays where it was drawn from
  function reframe(ms = 900, force = true) { const now = rig.pads; if (padGoal) rig.pads = padGoal; const p = framing(); rig.pads = now; if (!p) return; if (force) { moved = false; } else if (moved) { wake(); return; } rig.to(p, ms, undefined, undefined, holding()); state(); wake(); }
  const limits = () => { const m = M || { half: { x: 20, z: 20 } }; return { minH: 1.8, maxH: (home ? home.h : 60) * 1.35, x: m.half.x, z: m.half.z }; };
  let home = null;
  function measureHome() { if (!M) return; const s = sel; sel = null; home = framing(); if (panes) st.panes.measureZoom(rig, framing); sel = s; }

  /* ---- maps ---- */
  function script(id, bag = 'MAQUETTE_MODELS', end = '') {
    const W = window[bag] = window[bag] || {}; if (W[id]) return Promise.resolve(W[id]);
    return new Promise((ok, no) => { const s = document.createElement('script'); s.src = (models || base + 'models/') + id + end + '.js'; s.async = true; s.onload = () => { s.remove(); W[id] ? ok(W[id]) : no(new Error('Maquette: empty model ' + id)); }; s.onerror = () => { s.remove(); no(new Error('Maquette: could not load ' + s.src)); }; document.head.append(s); });
  }
  function fetchModel(id) {
    if (cache.has(id)) { const m = cache.get(id); cache.delete(id); cache.set(id, m); return Promise.resolve(m); }
    if (!loading.has(id)) loading.set(id, Promise.all([script(id), script(id, 'MAQUETTE_LIGHT', '-light').catch(() => null), fast && script(id, 'MAQUETTE_UNFOLD', '-unfold'), script('players', 'MAQUETTE_PLAYERS').catch(() => null), panes && script(id, 'MAQUETTE_SUNS', '-suns').catch(() => null)]).then(([b, light, fold, who, suns]) => { delete window.MAQUETTE_MODELS[id]; if (suns) { light.parts = suns.parts; delete window.MAQUETTE_SUNS[id]; } if (light) delete window.MAQUETTE_LIGHT[id]; if (fold) delete window.MAQUETTE_UNFOLD[id]; return buildModel(id, b, env, light, fold).then(async m => { if (who) await addPlayers(m, who, env, HIDES).catch(e => console.error(e)); return m; }); }).then(m => { if (!alive) { m.dispose(); return m; } cache.set(id, m); return m; }).finally(() => loading.delete(id)));
    return loading.get(id);
  }
  const trim = () => { for (const [k, m] of cache) { if (cache.size <= 3) break; if (m === M) continue; cache.delete(k); m.dispose(); } };
  const pause = ms => new Promise(r => setTimeout(r, ms));
  function clearOverlay() { spread.set(null); setMarkers([]); setNames([]); setThrows([]); drop(); hot = null; tw.stop('rest'); rest = 1; }
  // The opening view from as far away as its line drawing was made from: then the two cover each other exactly, whatever the shape of this window.
  function asDrawn() {
    const k = opening(), f = { ...k, fill: view === 'top' ? .97 : .985, level: 1 }, { W, H } = rig; rig.W = PICTURED.W; rig.H = PICTURED.H; const d = rig.fit(M.hull.upper, { ...f, pads: PICTURED.pads }).h / 2 / Math.tan(k.fov * RAD / 2); rig.W = W; rig.H = H;
    let p, fov = k.fov; for (let i = 0; i < 6; i++) { p = rig.fit(M.hull.upper, { ...f, fov }); fov = 2 * Math.atan(p.h / 2 / d) / RAD; } return p;
  }
  // theme: gives the light of this map, which takes over while the old one is out. drawn: asked once the model is there, gives the milliseconds its line drawing takes to go, 0 without one. The light then comes up inside the lines, and the camera waits until they are gone.
  async function loadMap(id, o = {}) {
    if (id === mapId && (M && M.id === id || loading.has(id))) return loading.get(id);
    const my = ++token, first = !M; mapId = id; clearOverlay(); if (standing) leaveStand(0);
    tw.run('overlay', 220, k => { overlay *= 1 - k; });
    // the light goes down on the old map while the new one is fetched
    const down = first || reducedMotion ? null : new Promise(r => { const a = st.lit; tw.run('light', 380, k => { st.setLight(a * (1 - k)); fade(1 - k); }, { fn: ease.soft, done: r }); });
    let m; try { m = await fetchModel(id); } catch (e) { if (my === token) { mapId = null; if (M) { mapId = M.id; lightUp(500); } throw e; } return; }
    if (down) await Promise.race([down, pause(420)]); if (my !== token || !alive) return; if (o.theme) { tw.stop('theme'); tw.stop('relight'); st.retheme(o.theme())(1); goalLook = lookOf(st.theme); } if (fast) { const there = patience(); try { warm(m.all); warm([...m.stores, ...m.casts, ...m.real], st.sh); await warmed; for (const x of new Set(m.all.map(o => o.material.uniforms?.tMap?.value))) if (x?.image && alive && !lost) { R.initTexture(x); await pause(0); } await ready(); if (my !== token || !alive) return; lower = inside = false; const ok = lightFor(m); wake(); if (!await ok || my !== token || !alive) return; stored.show(); } finally { there(); } }
    if (M) { world.remove(...M.all); st.casters.remove(...M.casts); st.reals.clear(); }
    M = m; world.add(...M.all); st.casters.add(...M.casts); if (M.real.length) st.reals.add(...M.real); level = 'upper'; for (const l of Object.values(M.levels)) { l.uLift.value = 0; l.uAlpha.value = 1; l.show = 1; if (l.uSkirt.value.x > 0) l.uSkirt.value.y = 0; } levelLook();
    M.top = Math.max(...Object.values(M.levels).map(l => l.top)); rig.radius = M.rad + 6; st.aim(M);
    const g = st.groundMat.uniforms; contacts(); g.uLower.value = 0; g.uContact.value.set(0, 0, M.size, 0); g.uFloor.value.z = M.rad * 2.5;
    tw.stop('level'); moved = false; measureHome(); const p = home; tw.stop('cam');
    const wait = p && !reducedMotion && o.drawn?.() || 0; hold = performance.now() + wait;
    if (wait) { rig.cur = asDrawn(); rig.to(p, 650, ease.soft, null, wait); }
    else if (p) { rig.cur = clone(p); if (!reducedMotion) { rig.cur.az -= (first ? 9 : 5) * RAD; rig.cur.el -= 3 * RAD; rig.cur.h *= 1.05; } rig.to(p, first ? 1700 : 1100, ease.out); }
    fade(0); lightUp(first ? 1250 : 850); clearTimeout(aheadTimer); aheadTimer = setTimeout(lookAhead, 1800); overlay = 0; tw.run('overlay', 500, k => { overlay = k; }, { delay: first ? 750 : 420, fn: ease.soft });
    if (glowing) setSpread(glowing); introDone = true; trim(); state(); wake();
  }
  function contacts() { const g = st.groundMat.uniforms; g.tContact.value = M.contact.texture; g.tContact2.value = (M.contact2 || M.contact).texture; }
  function fade(k) { if (!M) return; world.visible = k > .001; for (const l of Object.values(M.levels)) { l.fade = k; } levelLook(); }
  function lightUp(ms) { tw.run('light', ms, (k, u) => { const a = clamp(u * 3.2, 0, 1); fade(ease.soft(a)); st.setLight(ease.soft(clamp(u * 1.05, 0, 1))); st.setSun(1 - (1 - u) ** 3); }, { done: () => { st.setLight(1); st.setSun(1); fade(1); } }); }
  // Applies lift and opacity of both storeys. A fading storey is drawn depth first, so it fades as one clean surface.
  function levelLook() {
    if (!M) return; for (const l of Object.values(M.levels)) { const a = (l.show ?? 1) * (l.fade ?? 1), solid = a > .999; l.uAlpha.value = a; const vis = a > .004; for (const m of l.meshes) { m.visible = vis; if (fast && m.isMesh && m.material.depthWrite) m.material.blending = solid ? NoBlending : CustomBlending; } for (const m of l.pre) m.visible = vis && !solid; for (const m of l.casts) m.visible = (l.show ?? 1) > .004; }
    if (alone) for (const m of M.players || []) m.visible = false;
    for (const m of M.real) m.visible = !m.lifted || (M.levels.upper.show ?? 1) < .5; // the storey above still stands over the lower one
    if (fast) st.ground.renderOrder = Object.values(M.levels).every(l => (l.show ?? 1) * (l.fade ?? 1) > .999 || (l.show ?? 1) < .004) ? 5 : 0; // after the map, so that the floor under it is never drawn at all
    st.shadowDirty = true;
  }
  // In first person nobody else is there: they would stand in front of the aim point, and one of them in your eyes.
  let alone = false; function company() { const a = rig.fp > .3; if (a !== alone) { alone = a; levelLook(); } }
  function setLevel(v) {
    v = v === 'lower' ? 'lower' : 'upper'; if (v === level) return; level = v; if (!M || !M.hasLower) { for (const l of M ? Object.values(M.levels) : []) l.show = 1; return; }
    const L = M.levels.upper, a = (L.uLift.value) / LIFT, b = v === 'lower' ? 1 : 0;
    tw.run('level', 750, k => { const t = lerp(a, b, k); L.uLift.value = t * LIFT; if (L.foot > .1) L.uSkirt.value.y = ease.soft(clamp(t * 5, 0, 1)); st.groundMat.uniforms.uLower.value = t; L.show = 1 - ease.soft(clamp((t - .12) / .7, 0, 1)); levelLook(); }, { fn: ease.io });
    if (fast) { lower = v === 'lower'; relight(400); } measureHome(); reframe(750, false); wake();
  }

  /* ---- stored light ---- */
  const kept = new Map(), lookOf = t => { const k = JSON.stringify(t); if (!kept.has(k)) kept.set(k, Object.assign(st.resolve(t), { key: ++looks })); return kept.get(k); }; // the same look is the same object, so its light can be found again
  let lower = false, inside = false, goalLook = lookOf(st.theme); // what the light is stored for: with the upper storey lifted off or not, and for standing in the map
  function lightFor(m = M) { const key = [m.id, goalLook.key, lower, inside].join(); return stored.want({ key, M: m, look: goalLook, lower, inside, rush: m !== M }); }
  // next: gives the theme that is likely to be asked for next on this map. Its light is made once everything else is done.
  let next = null, aheadTimer = 0; function expect(f) { next = f; } function lookAhead() { if (!fast || !next || !M || standing || M.id !== mapId) return; const look = lookOf({ ...st.theme, ...next() }), k = l => [M.id, l.key, lower, inside].join(); if (stored.on?.key === k(goalLook)) stored.ahead({ key: k(look), M, look, lower, inside, back: { M, look: goalLook, lower, inside } }); }
  // Stores the light for what is asked now, then fades it in beside run, which gets 0..1.
  function relight(ms, run) { const my = ++lightTurn; lightFor().then(ok => { if (!ok || my !== lightTurn || !alive) return; tw.run('relight', ms, k => { stored.show(k); run && run(k); effect?.relight?.(); }, { fn: ease.soft, done: lookAhead }); }); wake(); }

  /* ---- throws ---- */
  function setThrows(list) {
    list = list || []; const sig = M ? M.id + list.map(l => l.id + l.path.length + l.type).join() : ''; if (sig === throwSig && (M || !list.length)) return; throwSig = sig;
    const keep = new Map(arcs.map(a => [a.id, a])), next = [];
    if (M) for (const l of list) { if (!l.path || l.path.length < 6) continue; const old = keep.get(l.id); if (old && old.L.path === l.path && old.map === M) { keep.delete(l.id); next.push(old); } else { const a = new Arc(l, env); a.map = M; a.born = reducedMotion ? 1 : 0; fx.add(a.group); next.push(a); } }
    for (const a of keep.values()) { fx.remove(a.group); a.dispose(); }
    arcs = next; if (!reducedMotion && arcs.some(a => a.born < 1)) tw.run('born', 700, k => { for (const a of arcs) if (a.born < 1) a.born = Math.max(a.born, k >= 1 ? 1 : k); }, { fn: ease.soft });
    if (hot && !arcs.some(a => a.id === hot)) setHot(null); wake();
  }
  function setHot(id) {
    id = id ?? null; if (id === hot) return; hot = id; if (foot) { const f = foot; foot = null; fx.remove(f.mesh); f.dispose(); }
    const a = id != null && !sel && arcs.find(x => x.id === id); if (a) { foot = new Footprint(a.L, env); fx.add(foot.mesh); tw.run('foot', 420, k => { if (foot) foot.set(k, k); }, { fn: ease.out }); }
    const from = arcs.map(x => x.heat || 0), to = arcs.map(x => id == null ? 0 : x.id === id ? 1 : -1), list = arcs;
    tw.run('hot', 220, k => list.forEach((x, i) => { x.heat = lerp(from[i], to[i], k); }), { fn: ease.soft }); wake();
  }
  // While a throw is open the others are only points, at whichever end lies further from its own. rest: 1 when nothing is open
  let rest = 1;
  const turnTo = to => { const from = rest; tw.run('rest', 600, k => { rest = lerp(from, to, k); }, { fn: ease.soft }); };
  const endOf = a => { const p = a.pts, q = selArc.pts, i = p.length - 1; return p[i].distanceTo(q[q.length - 1]) > p[0].distanceTo(q[0]) ? i : 0; };
  function drop() { // forget the selected throw
    flight = null; playing = false; ball.visible = false; tw.stop('bloom'); tw.stop('wait'); if (effect) { fx.remove(effect.group); fxCast.remove(effect.cast); effect.dispose(); effect = null; st.shadowDirty = true; }
    if (selArc) { fx.remove(selArc.group); fxCast.remove(selArc.cast); selArc.dispose(); selArc = null; st.shadowDirty = true; } sel = null;
  }
  function select(L, v) {
    if (!L) { if (!sel) return; setHot(null); turnTo(1); if (standing) leaveStand(500); const e = effect, a = selArc; effect = selArc = null; flight = null; playing = false; ball.visible = false; tw.stop('bloom'); tw.stop('wait'); sel = null;
      if (a) { fx.remove(a.group); fxCast.remove(a.cast); a.dispose(); }
      if (e) tw.run('out', 320, k => { e.set(e.k, 1 - k); stored?.cast(e, 1 - k); st.shadowDirty = true; }, { done: () => { fx.remove(e.group); fxCast.remove(e.cast); e.dispose(); st.shadowDirty = true; } });
      reframe(1000); return; }
    if (!M || !L.path) return;
    if (sel && sel.id === L.id && selArc.map === M) { if (v) aimAt(L, v); return; }
    if (standing) leaveStand(600); drop(); setHot(null); sel = L; selArc = new Arc(L, env); selArc.map = M; fx.add(selArc.group); fxCast.add(selArc.cast); effect = new Effect(L, env); fx.add(effect.group); fxCast.add(effect.cast); aimAt(L, v || {}); turnTo(0);
    reframe(1200); play(reducedMotion ? 0 : 650 + holding());
  }
  function aimAt(L, v) { const e = v.eye || (L.stand ? [L.stand[0], L.stand[1], L.stand[2] + 64] : L.path.slice(0, 3)); rig.setLook(M.toWorld(...e), v.yaw ?? L.yaw ?? 0, v.pitch ?? L.pitch ?? 0); }
  function play(wait) {
    if (!sel) return; tw.stop('bloom'); effect.set(0); st.shadowDirty = true; playing = true; flight = null; ball.visible = false; state();
    if (reducedMotion) { selArc.head = 2; finish(); return; }
    selArc.head = 0; selArc.ahead = .34; tw.run('wait', wait, () => {}, { done: () => { flight = { t: 0 }; ball.visible = true; wake(); } });
  }
  function finish() {
    flight = null; selArc.head = 2; ball.visible = false; const e = effect;
    tw.run('bloom', sel.type === 'smoke' ? 1150 : sel.type === 'molotov' ? 900 : 480, k => { e.set(k); st.shadowDirty = true; }, { fn: k => k, done: () => { playing = false; state(); } });
  }
  function replay() { if (!sel) return; play(standing ? 350 : 200); wake(); }
  function stand(v) {
    v = !!v; if (v === standing || (v && !sel)) return; if (!v) return leaveStand(1000);
    standing = true; const a = rig.fp, L = rig.look; aimAt(sel, { eye: null, ...lastAim() }); tw.run('fp', 1300, k => { rig.fp = lerp(a, 1, k); }, { fn: ease.io }); if (fast) { inside = true; relight(400); } state(); wake(); return L;
  }
  let aim0 = null; const lastAim = () => { const l = rig.look; return aim0 && aim0.id === sel.id ? aim0.v : (aim0 = { id: sel.id, v: { eye: fromWorld(l.eye), yaw: l.yaw / RAD, pitch: l.pitch / RAD } }).v; };
  const fromWorld = p => [(p.x - M.off.x) / S, -(p.z - M.off.z) / S, (p.y - M.off.y) / S];
  function leaveStand(ms) { if (!standing) return; standing = false; aim0 = null; if (fast) { inside = false; relight(400); } const a = rig.fp; tw.run('fp', ms, k => { rig.fp = lerp(a, 0, k); if (k >= 1 && sel) { /* back to the framed view */ } }, { fn: ease.io }); state(); wake(); }

  /* ---- markers ---- */
  function setMarkers(list) {
    if (!markers.set(M ? list || [] : [], (x, y, z, v) => M.toWorld(x, y, z, v))) return;
    for (const m of markers.order) if (m.kind === 'place') { const f = M.floorAt(m.world.x, m.world.z, m.world.y); if (f != null && Math.abs(f - m.world.y) < 3) m.world.y = f; }
    else if (SEEN.has(m.kind)) m.world.y = M.floorAt(m.world.x, m.world.z, m.world.y) ?? m.world.y; // nobody knows how high: the floor nearest to the guess
    markers.changed = true; wake();
  }
  // A light running over the floor, on the map it is for (spread.js). It moves like water does, and where nothing may move by itself it is drawn afresh now and then
  let glowing = null; const SEEN = new Set(['seen', 'lost', 'old']);
  function setSpread(d) { glowing = d || null; spread.set(M && d?.map === M.id ? d : null, M); touched = performance.now(); wake(); }
  const pulse = setInterval(() => { if (spread.on && !raf && !document.hidden && inView) wake(); }, 1200);
  // A roof that was cut off has no name here: it would hang in the air
  const stands = n => { const p = M.toWorld(n.x, n.y, n.z), f = M.floorAt(p.x, p.z, p.y); return f == null || p.y - f < 60 * S; };
  function setNames(list) { if (names.set(M ? (list || []).filter(stands) : [], (x, y, z) => M.toWorld(x, y, z))) wake(); }
  const yawOnScreen = it => { const a = rig.project(it.world, tmp).clone(), y = it.yaw * RAD, b = rig.project(new Vector3(it.world.x + Math.cos(y) * .5, it.world.y, it.world.z - Math.sin(y) * .5), tmp); return Math.atan2(b.y - a.y, b.x - a.x) / RAD; };

  /* ---- picking ---- */
  function nearThrow(p, r) {
    if (rig.fp > 0 || overlay < .5) return { id: null, d: r }; let best = r, id = null;
    for (const a of arcs) { const s = a.scr; if (sel) { if (a.id === sel.id) continue; const i = endOf(a) * 2, d = Math.hypot(p.x - s[i], p.y - s[i + 1]); if (d < best) { best = d; id = a.id; } continue; } for (let i = 0; i < s.length - 2; i += 2) { const x = s[i], y = s[i + 1], dx = s[i + 2] - x, dy = s[i + 3] - y, t = clamp(((p.x - x) * dx + (p.y - y) * dy) / (dx * dx + dy * dy || 1), 0, 1), d = Math.hypot(p.x - x - dx * t, p.y - y - dy * t) - (i > s.length - 6 ? 5 : 0); if (d < best) { best = d; id = a.id; } } }
    return { id, d: best };
  }
  const pickThrow = (p, r) => nearThrow(p, r).id;
  const touch = () => { if (!moved) { moved = true; state(); } wake(); };
  const miss = how => { if (M && !standing) emit('miss', how); }; // a click or tap on the bare map
  const grips = panes || [canvas], own = (e, a, at) => !panes ? a : Object.fromEntries(Object.entries(a).map(([k, f]) => [k, at.includes(k) ? (x, y, ...r) => { const p = st.panes.toFirst(e, rig); return k === 'pan' ? f.call(a, x * p.s, y * p.s) : f.call(a, x == null ? x : p.x(x), y == null ? y : p.y(y), ...r); } : f]));
  const mouse = {
    hover(p) { const id = p && pickThrow(p, 8); if ((id || null) !== hovered) { hovered = id || null; canvas.style.cursor = hovered ? 'pointer' : ''; emit('hover', hovered ? { kind: 'throw', key: hovered } : null); } },
    click(p, again) { const id = pickThrow(p, 9); if (id) emit('pick', { kind: 'throw', key: id }); else if (!again) miss('mouse'); },
    orbit(dx, dy) {
      if (!M) return;
      if (standing) { const l = rig.lookGoal, k = l.fov * RAD / rig.H; l.yaw += dx * k; l.pitch = clamp(l.pitch - dy * k, -85 * RAD, 85 * RAD); wake(); return; }
      rig.grab(); if (view === 'top') rig.panBy(dx, dy); else { rig.goal.az -= dx * .0052; rig.goal.el += dy * .0042; } rig.bound(limits()); touch();
    },
    pan(dx, dy) { if (!M) return; if (standing) return this.orbit(dx, dy); rig.grab(); rig.panBy(dx, dy); rig.bound(limits()); touch(); },
    zoomAt(x, y, f) { zoom(f, x, y); }, zoom,
  }, detach = grips.map(e => attachInput(e, labels, own(e, mouse, ['pan', 'zoomAt'])));
  /* ---- fingers ---- */
  // What a finger rests on: the first surface its line of sight meets, or the ground around the map.
  function surface(x, y) {
    const { o, d } = rig.ray(x, y), low = level === 'lower'; if (d.y > -1e-4) return null; const to = -o.y / d.y, p = new Vector3(), step = .12 / Math.hypot(d.x, d.y, d.z);
    for (let s = Math.max(0, (M.top + .1 - o.y) / d.y), n = 0; s < to && n < 700; s += step, n++) { p.copy(o).addScaledVector(d, s); if (M.topAt(p.x, p.z, low) >= p.y) return p; }
    return rig.under(x, y, 0, 3.5);
  }
  let held = null; // {look} in first person, {dy} on the map
  const hand = {
    wake, turns: () => view !== 'top' && !standing,
    begin(x, y) {
      held = null; if (!M) return; if (standing) { const l = rig.look; held = { look: { yaw: l.yaw, pitch: l.pitch, fov: l.fov }, x, y }; return; }
      if (tw.has('cam')) rig.grab(); rig.goal = clone(rig.cur); let dy = 0, a = surface(x, y); while (!a && dy < rig.H) { dy += 12; a = surface(x, y + dy); } // above the horizon: hold the nearest ground below it
      if (a) { rig.take(a); held = { dy }; }
    },
    hold(x, y, z, turn, tilt) {
      if (!held || !M || !!held.look !== standing || !standing && tw.has('cam')) return 'gone';
      if (standing) { const s = held.look, k = s.fov * RAD / rig.H, a = { yaw: s.yaw + (x - held.x) * k, pitch: clamp(s.pitch - (y - held.y) * k, -85 * RAD, 85 * RAD), fov: clamp(s.fov / z, 18, 90) }; Object.assign(rig.look, a); Object.assign(rig.lookGoal, a); wake(); return true; }
      const go = rig.place(x, y + held.dy, z, turn, tilt, limits()); touch(); return go;
    },
    zoomTo(x, y, f) { if (!M) return; if (standing) return zoom(f); this.begin(x, y); if (held) { const dy = held.dy; tw.run('cam', 260, k => rig.place(x, y + dy, f ** k, 0, 0, limits()), { fn: ease.soft }); touch(); } },
    tap(p) { const t = nearThrow(p, sel ? 12 : 18), m = markers.closest(p, sel ? 12 : 22); if (m && (!t.id || m.d < t.d)) { emit('pick', { kind: m.kind, key: m.key }); return true; } if (t.id) emit('pick', { kind: 'throw', key: t.id }); return !!t.id; },
    miss() { miss('touch'); },
  }, fingers = grips.map(e => attachTouch(e, labels, own(e, hand, ['begin', 'hold', 'zoomTo']), reducedMotion));
  function zoom(f, x, y) {
    if (!M || !(f > 0)) return; if (standing) { rig.lookGoal.fov = clamp(rig.lookGoal.fov / f, 18, 90); wake(); return; }
    rig.grab(); const g = rig.goal, l = limits(), h = clamp(g.h / f, l.minH, l.maxH), k = h / g.h, c = x == null ? null : rig.under(x, y, g.t.y);
    if (c) { const u = g.t.y; g.t.sub(c).multiplyScalar(k).add(c); g.t.y = u; } g.h = h; rig.bound(l); touch();
  }

  /* ---- frame loop ---- */
  function sync(now) {
    company();
    const show = overlay * (1 - clamp(rig.fp * 1.6, 0, 1)), up = clamp(rig.unitPx * 30 / Math.max(.35, Math.cos(rig.cur.el)), .5, 2.2) * (1 - ease.soft(clamp((rig.cur.el / RAD - 72) / 16, 0, 1))), line = st.u.line.value;
    const sk = clamp(rig.fp * 1.4 - .4, 0, 1); sky.visible = sk > .001; st.inside(sk); if (sky.visible) { const u = sky.material.uniforms; u.uA.value = sk; u.uInv.value.multiplyMatrices(rig.cam.matrixWorld, rig.cam.projectionMatrixInverse); u.uEye.value.copy(rig.cam.position); }
    const mz = rig.W < 600 ? .8 : 1; marks.begin();
    const shown = p => markers.order.some(m => m.kind === 'place' && m.mini && m.vis && !m.gone && Math.hypot(m.world.x - p.x, m.world.z - p.z) < 16 * rig.unitPx); // the small place there already shows what lands
    for (const a of arcs) {
      const h = a.heat || 0, b = (a.born ?? 1) * show * (sel && a.id === sel.id ? 0 : 1), q = h < 0 ? 1 + h * .72 : 1; a.head = a.born < 1 ? a.born * 1.02 : 2; a.ahead = 0;
      const calm = st.dark ? .56 : .74; a.style((calm + Math.max(0, h) * (1 - calm)) * q * lerp(Math.max(0, h) * .6, 1, rest), 1.5 + Math.max(0, h) * 1.1, Math.max(0, h) * .5 + .5); a.sync(b, rig.unitPx); a.group.visible = b > .01;
      if (b > .01) { for (let i = 0; i < a.pts.length; i++) { rig.project(a.pts[i], tmp); a.scr[i * 2] = tmp.x; a.scr[i * 2 + 1] = tmp.y; }
        if (sel) { const i = endOf(a), t = arcs.some(o => o !== a && o.id !== sel.id && arcs.indexOf(o) < arcs.indexOf(a) && Math.hypot(o.scr[endOf(o) * 2] - a.scr[i * 2], o.scr[endOf(o) * 2 + 1] - a.scr[i * 2 + 1]) < 5); if (!t || h > 0) marks.add(a.pts[i], i ? markKind(a.L.blocks ? 'block' : a.L.type) : 0, ((i ? 5 : 3.2) + Math.max(0, h) * 1.6) * mz, i && (a.L.type !== 'smoke' || st.dark) ? COL[a.L.type] : line, b * (.34 + Math.max(0, h) * .66)); continue; }
        const twin = arcs.some(o => o !== a && arcs.indexOf(o) < arcs.indexOf(a) && Math.hypot(o.scr[0] - a.scr[0], o.scr[1] - a.scr[1]) < 9); // throws from one spot share one ring
        if (!twin) marks.add(a.pts[0], 0, (3.2 + Math.max(0, h) * 1.4) * mz, line, b * q * .9); if (h > 0 || !shown(a.pts[a.pts.length - 1])) marks.add(a.pts[a.pts.length - 1], markKind(a.L.blocks ? 'block' : a.L.type), (5 + Math.max(0, h) * 2.4) * mz, a.L.type === 'smoke' && !st.dark ? line : COL[a.L.type], b * q * clamp(a.born * 3 - 2, 0, 1)); }
    }
    if (selArc) {
      selArc.style(1, 2.5, 1); selArc.sync(overlay, rig.unitPx, true); if (effect) { const c = effect.c; const n = standing ? 0 : level === 'upper' && M.coveredAt(c.x, c.y, c.z) ? 9 : hidden(c, sel.type === 'smoke' ? .7 : .25, rig.cur.az, rig.cur.el); effect.through(n > (effect.seen ? 0 : 1)); } marks.add(selArc.pts[0], 0, 5, line, show);
      if (flight) { const f = M.floorAt(ballPos.x, ballPos.z, ballPos.y); if (f != null && f < ballPos.y + .3) marks.add(tmp.set(ballPos.x, f + .02, ballPos.z), 5, 9, st.dark ? BLACK : BLACK, .55); }
    }
    if (markers.changed) { markers.changed = false; pins.set(markers.order.filter(m => m.kind === 'place' && !m.mini && m.vis).map(m => m.world)); }
    if (!sel) for (const m of markers.order) if (m.kind === 'place' && !m.mini && m.vis) marks.add(m.world, 0, 3 * mz, line, show); // every leader stands on a point
    if (fast) { effect?.prepare?.(); if (!tw.has('out')) stored.cast(effect); }
    marks.end(); pins.sync(up, sel ? 0 : show); markers.show = show; markers.coming = overlay < .05 && rig.fp < .1 && !sel && tw.has('overlay');
    if (foot) foot.mesh.visible = !sel && show > .02;
    if (flight) { ball.position.copy(ballPos); ball.material.depthTest = !(level === 'upper' && !standing && M.coveredAt(ballPos.x, ballPos.y, ballPos.z)); const d = rig.project(ballPos, tmp).z; ball.scale.setScalar(Math.max(.05, 4.6 * rig.px * Math.max(.1, d))); ball.material.uniforms.uCol.value.copy(sel.type === 'smoke' ? WHITE : COL[sel.type]); }
    const again = M ? markers.update(rig, sel ? Math.max(up, sel.type === 'smoke' ? 3.1 : sel.type === 'molotov' ? 1.1 : .9) * (1 - ease.soft(clamp((rig.cur.el / RAD - 72) / 16, 0, 1))) : up, now, yawOnScreen, reducedMotion) : false;
    if (M && names.list.length) names.update(rig, markers.order.flatMap(m => m.vis && !m.gone && m.boxes || [])); return again;
  }
  // ?speed in the address: what this device makes of it, in a corner of the screen, to read out or take a picture of.
  const gauge = /[?&]speed\b/.test(location.search) ? (() => {
    const el = document.createElement('pre'), gl = R.getContext(), x = gl.getExtension('WEBGL_debug_renderer_info'), name = x ? gl.getParameter(x.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER), ms = []; let shown = 0;
    el.style.cssText = 'position:fixed;left:8px;top:64px;z-index:99;margin:0;padding:8px 10px;border-radius:6px;background:#000c;color:#fff;font:12px/1.45 monospace;pointer-events:none;white-space:pre-wrap;max-width:60vw'; el.textContent = 'Turn the map'; document.body.append(el);
    return raw => { if (raw > 1000) return; ms.push(raw); if (ms.length > 120) ms.shift(); const now = performance.now(); if (now - shown < 500 || ms.length < 20) return; shown = now; const s = [...ms].sort((a, b) => a - b), at = q => s[Math.floor(q * (s.length - 1))].toFixed(0);
      el.textContent = `${(1000 / (ms.reduce((a, b) => a + b) / ms.length)).toFixed(0)} frames a second while moving\nmiddle ${at(.5)} ms, slow ones ${at(.95)} ms\n${st.w} x ${st.h}, drawn at ${Math.round(st.scale * 100)}%\n${fast ? `stored light ${stored.size}${stored.busy ? ', still storing' : ''}` : `live light${refused() && `, because the card refused the stored one: ${refused()}`}`}\n${name}`; };
  })() : null;
  function tick(now) { try { frame(now); } catch (e) { fail('drawing stopped: ' + e.message, false); throw e; } }
  function frame(now) {
    raf = 0; if (!alive || lost) return; const quiet = !active && !tw.m.size && !flight, resting = quiet && st.n >= st.frames; if (fast && stored.job) stored.job.still = quiet;
    if (spread.on) spread.tick();
    // on a tablet it also holds still while you scroll the page, which needs the graphics card itself then
    const page = fast && now < stored.calm; if (resting && st.split && (now - drawn < 30 || page)) { if (page) last = now; if (fast && stored.job) { const had = stored.job; if (!stored.step()) { if (!had.ahead) st.n = 0; lookAhead(); wake(); return; } } raf = requestAnimationFrame(tick); return; } const raw = last ? now - last : 16, dt = Math.min(raw, 50); last = now;
    if (fast && now < stored.paged && M && st.n && !active && !tw.m.size && !flight) { last = now; raf = requestAnimationFrame(tick); return; } // nor does it refine its picture then
    if (fast && quiet && M && st.n && stored.job && !stored.job.shown) { last = now; stored.step(); raf = requestAnimationFrame(tick); return; } // somebody waits for the other side: all the graphics card can do goes there, and the picture is refined in the new light
    if (!rig.W || rig.W < 2) return; if (!reducedMotion) st.light.uTime.value += dt / 1000;
    raf = 1; for (const f of fingers) f.step(dt); raf = 0; /* it may ask for this very frame, not for another */ let busy = active; active = false; if (tw.tick(dt, raw)) busy = true; if (rig.damp(dt)) busy = true;
    if (flight && sel) { flight.t += dt / 1000; selArc.head = flight.t / selArc.fly; selArc.at(Math.min(flight.t, selArc.fly), ballPos); st.shadowDirty = true; busy = true; if (flight.t >= selArc.fly) finish(); }
    if (busy) { if (raw < 200) st.pace(raw); gauge?.(raw); rig.update(); clearTimeout(markerTimer); if (sync(now)) markerTimer = setTimeout(wake, 280); }
    if (busy) late = 0; else if (!st.n) { st.split = moves() && watched(); if (st.split) fx.traverse(o => o.layers.set(MOVES)); }
    else if (st.n >= st.frames && st.split) { if (raw > (fast ? 55 : 75) && raw < 1000) { if (++late === 8) tired++; } else late = Math.max(0, late - 1); }
    if (panes) st.panes.pace(raw); if (busy) emit('view', { az: rig.cur.az / RAD, el: rig.cur.el / RAD });
    if (M || !introDone && !fast) st.frame(rig, !busy); if (!busy && !panes) look3(); drawn = now; const had = stored?.job, more = fast && !(busy && had?.shown) && stored.step(); if (had?.shown && !stored.job) { if (!had.ahead) { st.n = 0; active = true; } lookAhead(); } // the finer light is there: draw the view afresh
    if (busy || active || more || st.n < st.frames || st.split && watched()) { if (!raf) raf = requestAnimationFrame(tick); }
  }
  function resize() { const w = canvas.clientWidth, h = canvas.clientHeight; if (w < 2 || h < 2) return; const moved = panes && st.panes.measure(canvas), box = panes ? st.panes.list[0] : { w, h }, same = box.w === rig.W && box.h === rig.H && !moved; rig.W = box.w; rig.H = box.h; const changed = st.size(w, h); if (panes) st.panes.size(st.dpr); if (same && !changed) return; markers.rim(); measureHome(); if (M) reframe(0, false); wake(); }
  function setPads(p) {
    const a = { ...rig.pads }, b = { left: p.left || 0, top: p.top || 0, right: p.right || 0, bottom: p.bottom || 0 }; if (padGoal && ['left', 'top', 'right', 'bottom'].every(k => Math.abs(padGoal[k] - b[k]) < .5)) return; const first = !padGoal; padGoal = b;
    const goal = (rig.pads = b, measureHome(), M && !moved ? framing() : null); rig.pads = a; if (first || !M) { rig.pads = b; if (goal) rig.to(goal, 0); wake(); return; }
    tw.run('pads', 700, k => { for (const s in b) rig.pads[s] = lerp(a[s], b[s], k); }); if (goal) rig.to(goal, 700); wake();
  }
  let padGoal = null;
  function setView(v) { v = v === 'top' ? 'top' : '3d'; if (v === view) return; view = v; if (standing) leaveStand(700); measureHome(); reframe(1000); }
  // Turns the map by quarters until this side of it is nearest to the bottom: degrees, 0 south, 90 east; null for the usual view. With no time for it, the next map opens that way
  function setFacing(d, ms = 1400) { const f = d == null ? null : d * RAD; if (f === facing) return; facing = f; if (!M || !ms) return; if (standing) leaveStand(700); measureHome(); reframe(ms); }
  function setTheme(t, ms = 0) { if (Object.keys(t).every(k => String(st.theme[k]) === String(t[k]))) return;
    if (fast) { const turn = st.retheme(t); goalLook = lookOf(st.theme); if (!M) return turn(1); tw.stop('relight'); stored.settle(); return relight(stored.has([M.id, goalLook.key, lower, inside].join()) ? ms : Math.min(ms, 600), turn); }
    tw.run('theme', M ? ms : 0, st.retheme(t)); wake(); }
  async function snapshot(w = 480, h = 360, o = {}) {
    if (!M || fast) return null; const W = rig.W, H = rig.H, pads = rig.pads, keep = [rig.cur, rig.fp], dpr = st.dpr, vis = [fx.visible, st.ground.visible], lit = st.lit;
    const a = new WebGLRenderTarget(w, h, { type: HalfFloatType, samples: 4 }), b = new WebGLRenderTarget(w, h, { type: HalfFloatType, depthBuffer: false }), c = new WebGLRenderTarget(w, h, { depthBuffer: false });
    rig.W = w; rig.H = h; rig.pads = { left: 0, top: 0, right: 0, bottom: 0 }; rig.fp = 0; st.dpr = 1; fx.visible = false; st.ground.visible = !!o.ground; st.setLight(1); fade(1); st.shadow();
    const lv = M.levels[level] ? level : 'upper'; rig.cur = rig.fit(M.hull[lv], { ...(o.view === 'top' ? TOP : HOME), fill: o.fill || .96, level: 1 });
    for (let i = 1; i <= 24; i++) { st.light.uFrame.value = i; rig.jx = (i * .754877 % 1) - .5; rig.jy = (i * .56984 % 1) - .5; rig.update(); st.draw(a, rig.cam); st.pass(X.COPY_FS, { tSrc: a.texture, uW: 1 }, b, 1 / i); }
    st.out(b.texture, c); const px = new Uint8Array(w * h * 4); R.readRenderTargetPixels(c, 0, 0, w, h, px); a.dispose(); b.dispose(); c.dispose();
    [rig.cur, rig.fp] = keep; rig.W = W; rig.H = H; rig.pads = pads; st.dpr = dpr; [fx.visible, st.ground.visible] = vis; st.setLight(lit); wake();
    const k = document.createElement('canvas'); k.width = w; k.height = h; const g = k.getContext('2d'), im = g.createImageData(w, h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const s = ((h - 1 - y) * w + x) * 4, d = (y * w + x) * 4, al = px[s + 3]; for (let i = 0; i < 3; i++) im.data[d + i] = al ? Math.min(255, px[s + i] * 255 / al) : 0; im.data[d + 3] = al; } g.putImageData(im, 0, 0); return k.toDataURL(o.type || 'image/png', o.quality);
  }
  // Puts one pane in the light of a theme, or k of the way (0..1) from it to another. The sun turns from the direction of the first to that of the second as plain numbers, so 250 to 70 passes 160, and 250 to 430 passes 340.
  function light(i, a, b = a, k = 1) { st.panes.light(i, lookOf({ ...DARK, ...a }), lookOf({ ...DARK, ...b }), k); if (kept.size > 400) kept.clear(); st.n = 0; if (!raf && alive && !lost) { last = 0; raf = requestAnimationFrame(tick); } }
  let gone = 0, losses = 0; // a browser may take the graphics card away, mostly while the page is out of sight, and gives it back after
  const lose = e => { e.preventDefault(); lost = true; looked = ''; losses++; setTimeout(() => losses--, 60000); if (losses > 2) return fail('the graphics card kept stopping', false); clearInterval(gone); let n = 0; gone = setInterval(() => { if (!alive || !lost) clearInterval(gone); else if (!document.hidden && ++n > 12) { clearInterval(gone); fail('the graphics card stopped', false); } }, 500); cancelAnimationFrame(raf); raf = 0; }, back = () => { lost = false; if (panes) st.panes.shadows(); else st.makeShadow(); st.w = 0; panes ? resize() : st.size(rig.W, rig.H); stored?.free(); for (const m of cache.values()) survey(m, env); if (M) { contacts(); st.casters.add(...M.casts); } st.shadowDirty = true; if (fast && M) { M.waves?.forEach(w => w.rebake?.()); effect?.rebake?.(); lightFor().then(ok => { if (ok) { stored.show(); wake(); } }); } wake(); };
  canvas.addEventListener('webglcontextlost', lose); canvas.addEventListener('webglcontextrestored', back);
  const ro = new ResizeObserver(() => resize()); for (const e of [canvas, ...panes || []]) ro.observe(e); resize();

  return {
    loadMap, expect, setPads, setView, setFacing, setLevel, setMarkers, setSpread, setNames, setThrows, setHot, select, replay, stand, zoom: f => zoom(f), setTheme, light, resize, snapshot,
    covered: (x, y, z) => { if (!M || M.id !== mapId || !M.hasLower) return false; const p = M.toWorld(x, y, z, tmp); return M.coveredAt(p.x, p.y, p.z); },
    at(x, y) { if (!M || M.id !== mapId || rig.fp > 0) return null; const p = surface(x, y); return p && M.topAt(p.x, p.z, level === 'lower') >= 0 ? fromWorld(p) : null; },
    reset() { if (standing) { const v = lastAim(); aimAt(sel, v); wake(); return; } reframe(1000); },
    on(e, f) { (on[e] || (on[e] = [])).push(f); return () => { on[e] = on[e].filter(x => x !== f); }; },
    dispose() { if (!alive) return; alive = false; cancelAnimationFrame(raf); clearTimeout(markerTimer); clearTimeout(aheadTimer); clearInterval(pulse); spread.dispose(); for (const t of LOOKS) removeEventListener(t, look, { capture: t !== 'focus' }); document.removeEventListener('visibilitychange', stir); io.disconnect(); ro.disconnect(); for (const f of [...detach, ...fingers.map(f => f.detach)]) f(); canvas.removeEventListener('webglcontextlost', lose); canvas.removeEventListener('webglcontextrestored', back); markers.dispose(); names.dispose(); drop(); setThrows([]); for (const a of arcs) a.dispose(); if (foot) foot.dispose(); marks.dispose(); pins.dispose(); sky.geometry.dispose(); sky.material.dispose(); ball.geometry.dispose(); ball.material.dispose(); for (const m of cache.values()) m.dispose(); cache.clear(); st.dispose(); },
    get sunny() { return !fast; }, // the sun moves from one side to the other, and is not faded
    get info() { return { frames: st.n, scale: st.scale, dpr: st.dpr, memory: { ...R.info.memory }, calls: R.info.render.calls, programs: R.info.programs?.length, pose: { az: rig.cur.az / RAD, el: rig.cur.el / RAD, h: rig.cur.h }, idle: !raf || !active && st.n >= st.frames && !stored?.busy, moving: st.split && !!raf }; },
    _: { sight: seen, gap, st, rig, tw, surface, beside: ([x, y]) => nearThrow({ x, y }, 99).d, get M() { return M; } },
  };
}
const PLAIN = 36; // less spread than this (sight.js) is worth a closer look. Most maps that are there have 45 and more, a mere shadow 5 to 31
const WHITE = new Color('#f4f2ee'), BLACK = new Color('#000000');
window.Maquette = { create, attachTouch };
