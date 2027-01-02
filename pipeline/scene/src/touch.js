// Fingers on the map, the way map apps do it. The spot you touch stays under your finger.
//   one finger           move, and let go to glide          two fingers          move, pinch and twist together
//   double tap           zoom in there                      two fingers up/down  tilt
//   double tap and hold  slide to zoom with one hand        two-finger tap       zoom out
// This file only reads the fingers. What a gesture does to the camera is behind `cam`, which index.js provides:
//   begin(x, y, kind)          take hold of the map at a pixel
//   hold(x, y, zoom, turn, tilt)  put the held spot under that pixel; the rest counts from the moment of begin.
//                              False when nothing moved, 'gone' when something else took the camera
//   zoomTo(x, y, factor), tap(p), miss() (a tap that hit nothing and did not become a double tap), turns() (false where twist and tilt mean nothing), wake()
import { clamp, wrap } from './util.js';

const SLOP = 9, TAP = 280, NEAR = 42;   // px a resting finger may wander, ms and px between the taps of a double tap
const ZOOM_SLOP = 5, TURN = 12, TURN_ZOOMING = 24; // px of travel before a pinch or a twist counts; a pinch is never a clean line, so a twist during one needs more
const TILT = .0052, SLIDE = Math.LN2 / 90; // radians, and zoom, per px
const WINDOW = 100, GLIDE = 325, GLIDE2 = 130, FASTEST = 4; // ms of history behind a glide, its time constants, px per ms

// calm: no glide, for people who asked for less motion
export function attachTouch(canvas, labels, cam, calm) {
  const ac = new AbortController(), o = { signal: ac.signal }, pts = new Map(), roots = [canvas, labels].filter(Boolean);
  let g = null, dirty = false, glide = null, lastTap = null, swallow = false, duo = null, left = null, alone = 0, used = 0;
  for (const r of roots) { r.style.touchAction = 'none'; r.style.userSelect = r.style.webkitUserSelect = 'none'; r.style.webkitTouchCallout = 'none'; }
  const at = e => { const r = canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const two = () => { const [a, b] = [...pts.values()]; return { a, b, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.max(12, Math.hypot(a.x - b.x, a.y - b.y)), t: Math.atan2(b.y - a.y, b.x - a.x) }; };
  const bare = e => canvas.contains(e.target) && !e.target.closest('[role=button], [data-l]'); // the map itself, not something on it that answers its own tap
  const claim = () => { swallow = true; lastTap = null; for (const id of pts.keys()) try { canvas.setPointerCapture(id); } catch {} }; // from here on it is no longer a tap on a label

  // Starts reading again from where the fingers are now, so adding or lifting one never makes the map jump.
  function restart(slide) {
    dirty = false;
    if (!pts.size) { g = null; return; }
    if (pts.size === 1) { const [p] = pts.values(); g = { n: 1, x0: p.x, y0: p.y, on: false, slide, log: [] }; return; }
    const m = two(); g = { n: 2, m, ax: m.a.x, ay: m.a.y, bx: m.b.x, by: m.b.y, on: false, turn: 0, t: m.t, log: [] };
  }
  const log = (t, x, y, z = 0, r = 0) => { const l = g.log; l.push({ t, x, y, z, r }); while (l.length > 2 && t - l[0].t > WINDOW) l.shift(); };
  function speed(l, now) { // per ms over the last moments; none if the fingers rested before they let go
    const b = l[l.length - 1], a = l.find(q => b && b.t - q.t <= WINDOW), dt = b ? b.t - a.t : 0; if (dt < 8 || now - b.t > 50) return null;
    const v = { x: (b.x - a.x) / dt, y: (b.y - a.y) / dt, z: (b.z - a.z) / dt, r: (b.r - a.r) / dt }, s = Math.hypot(v.x, v.y); if (s > FASTEST) { v.x *= FASTEST / s; v.y *= FASTEST / s; }
    v.z = clamp(v.z, -.006, .006); v.r = clamp(v.r, -.006, .006); return v;
  }
  const put = (...a) => { if (cam.hold(...a) === 'gone') restart(); };
  function one() {
    const [p] = pts.values();
    if (!g.on) { if (Math.hypot(p.x - g.x0, p.y - g.y0) < SLOP) return; claim(); g.on = true; g.x = p.x; g.y = p.y; g.slide ? cam.begin(g.x0, g.y0, 'slide') : cam.begin(p.x, p.y, 'move'); return; }
    put(...(g.slide ? [g.x0, g.y0, Math.exp((p.y - g.y) * SLIDE), 0, 0] : [p.x, p.y, 1, 0, 0]));
  }
  function pair() {
    const m = two(), ax = m.a.x - g.ax, ay = m.a.y - g.ay, bx = m.b.x - g.bx, by = m.b.y - g.by; g.turn += wrap(m.t - g.t); g.t = m.t;
    if (!g.on) {
      const far = Math.max(Math.hypot(ax, ay), Math.hypot(bx, by)); if (far < SLOP) return;
      // two fingers side by side going up or down together tilt the map; if only one has set off, wait a little for the other
      const up = (x, y) => Math.abs(y) > 3 && Math.abs(y) > 1.6 * Math.abs(x), A = up(ax, ay), B = up(bx, by), beside = Math.abs(g.ax - g.bx) > Math.abs(g.ay - g.by) * .8;
      if (cam.turns() && beside && (A || B) && far < 2 * SLOP && !(A && B) && Math.min(Math.hypot(ax, ay), Math.hypot(bx, by)) < 3) return;
      g.tilt = cam.turns() && beside && A && B && ay * by > 0; g.on = true; g.ty = m.y; g.z0 = Math.abs(m.d - g.m.d) > ZOOM_SLOP ? m.d : null; g.r0 = cam.turns() && Math.abs(g.turn) * m.d / 2 > (g.z0 == null ? TURN : TURN_ZOOMING) ? g.turn : null; g.m = m; if (g.tilt) g.log = []; cam.begin(m.x, m.y, g.tilt ? 'tilt' : 'pinch'); return;
    }
    if (g.tilt) { put(g.m.x, g.m.y, 1, 0, (m.y - g.ty) * TILT); return; }
    if (g.z0 == null && Math.abs(m.d - g.m.d) > ZOOM_SLOP) g.z0 = m.d;
    if (g.r0 == null && cam.turns() && Math.abs(g.turn) * m.d / 2 > (g.z0 == null ? TURN : TURN_ZOOMING)) g.r0 = g.turn;
    const z = g.z0 == null ? 1 : m.d / g.z0, r = g.r0 == null ? 0 : g.turn - g.r0; put(m.x, m.y, z, r, 0);
  }
  const read = () => { if (!dirty || !g) return; dirty = false; g.n === 1 ? one() : pair(); };
  function note(t) { // a sample for the glide, also before the first drawn frame: a quick flick can be over by then
    if (!g) return; if (g.n === 1) { if (!g.slide) { const [p] = pts.values(); log(t, p.x, p.y); } return; }
    if (!g.tilt) { const m = two(); log(t, m.x, m.y, !g.on || g.z0 == null ? 0 : Math.log(m.d / g.z0), !g.on || g.r0 == null ? 0 : g.turn + wrap(m.t - g.t) - g.r0); }
  }
  function letGo(v, x, y) { if (calm || !v || Math.hypot(v.x, v.y) < .06 && Math.abs(v.z) < 4e-4 && Math.abs(v.r) < 4e-4) return; cam.begin(x, y, 'glide'); glide = { v, x, y, z: 0, r: 0 }; cam.wake(); }

  function down(e) {
    clearTimeout(alone); swallow = false; if (e.pointerType === 'mouse') return; if (e.isPrimary) pts.clear(); // a first finger means no other is down, whatever was lost on the way
    if (pts.size > 1) return; read(); const p = at(e), now = e.timeStamp; left = null;
    const moving = glide && Math.hypot(glide.v.x, glide.v.y) > .05; glide = null; pts.set(e.pointerId, p);
    if (pts.size === 2) { duo = duo && now - duo.t < 160 && !g?.on ? { t: duo.t, ok: true } : null; claim(); restart(); return; }
    const again = lastTap && now - lastTap.t < TAP && Math.hypot(p.x - lastTap.x, p.y - lastTap.y) < NEAR; lastTap = null; duo = { t: now };
    restart(again); g.stopped = moving; if (again || moving) swallow = true; // the touch that stops a gliding map is not a tap on what happens to be there
  }
  function move(e) { const p = pts.get(e.pointerId); if (!p) return; Object.assign(p, at(e)); dirty = true; note(e.timeStamp); cam.wake(); }
  function up(e) {
    const p = pts.get(e.pointerId); if (!p) return; const now = e.timeStamp, tap = e.type === 'pointerup'; read(); const was = g, m = was.n === 2 ? two() : p, v = was.on ? speed(was.log, now) : null; pts.delete(e.pointerId);
    if (was.n === 2) { // fingers never lift at the same moment: remember the speed for the other one
      if (was.on || !tap) duo = null; left = v && { v, t: now, x: m.x, y: m.y }; if (duo) { duo.x = m.x; duo.y = m.y; } restart(); g.rest = true; return;
    }
    restart(); if (!tap) { lastTap = duo = left = null; return; }
    if (was.on) { letGo(v, p.x, p.y); return; }
    if (duo?.ok && duo.x != null) { if (now - duo.t < 320) cam.zoomTo(duo.x, duo.y, .5); duo = null; return; }
    if (left) { if (now - left.t < 120) letGo(left.v, left.x, left.y); left = null; return; }
    if (was.rest) return; // the last finger of a pinch is not a tap
    if (was.slide) { cam.zoomTo(p.x, p.y, 2); return; }
    if (!bare(e)) return; if (!was.stopped && cam.tap(p)) { swallow = true; used = performance.now(); return; } // what it opened may now lie under the finger, and the click that follows would close it
    lastTap = { t: now, x: p.x, y: p.y }; if (!was.stopped) alone = setTimeout(() => cam.miss?.(), TAP);
  }
  for (const r of roots) {
    r.addEventListener('pointerdown', down, o); r.addEventListener('pointermove', move, o); r.addEventListener('pointerup', up, o); r.addEventListener('pointercancel', up, o);
    r.addEventListener('contextmenu', e => { if (pts.size || e.pointerType === 'touch') e.preventDefault(); }, o);
    for (const t of ['touchstart', 'touchmove']) r.addEventListener(t, e => { if (e.touches.length > 1 && e.cancelable) e.preventDefault(); }, { ...o, passive: false }); // never zoom the page itself
  }
  // a drag that began on a label must not open it; a key press or the next tap still does
  for (const r of roots) r.addEventListener('click', e => { if (swallow && e.detail) { e.preventDefault(); e.stopImmediatePropagation(); } swallow = false; }, { ...o, capture: true });
  // what a tap opened can also scroll the page, and then its click lands on something outside the map
  document.addEventListener('pointerdown', () => { used = 0; }, { ...o, capture: true });
  document.addEventListener('click', e => { if (used && e.detail && performance.now() - used < 400) { e.preventDefault(); e.stopImmediatePropagation(); swallow = false; } used = 0; }, { ...o, capture: true });
  document.addEventListener('visibilitychange', () => { if (document.hidden) { clearTimeout(alone); pts.clear(); restart(); glide = lastTap = duo = left = null; } }, o);
  return {
    // Once per drawn frame, so both fingers are read together.
    step(dt) {
      read(); if (!glide) return; const q = glide, v = q.v, a = Math.exp(-dt / GLIDE), b = Math.exp(-dt / GLIDE2);
      q.x += v.x * GLIDE * (1 - a); q.y += v.y * GLIDE * (1 - a); q.z += v.z * GLIDE2 * (1 - b); q.r += v.r * GLIDE2 * (1 - b); v.x *= a; v.y *= a; v.z *= b; v.r *= b;
      if (cam.hold(q.x, q.y, Math.exp(q.z), q.r, 0) !== true || Math.hypot(v.x, v.y) < .012 && Math.abs(v.z) < 1e-4 && Math.abs(v.r) < 1e-4) glide = null; else cam.wake();
    },
    detach: () => { clearTimeout(alone); ac.abort(); },
  };
}
