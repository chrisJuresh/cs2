// Camera rig. A pose is {t: target, az, el, h: visible height at the target, fov}; h keeps framing steady while fov changes.
import { Matrix4, PerspectiveCamera, Quaternion, Vector3 } from 'three';
import { RAD, clamp, ease, lerp, wrap } from './util.js';

const V = () => new Vector3();
const basis = (az, el) => {
  const f = new Vector3(-Math.sin(az) * Math.cos(el), -Math.sin(el), -Math.cos(az) * Math.cos(el));
  const r = new Vector3(Math.cos(az), 0, -Math.sin(az));
  return { f, r, u: V().crossVectors(r, f) };
};
export const clone = p => ({ t: p.t.clone(), az: p.az, el: p.el, h: p.h, fov: p.fov });
const mix = (a, b, k) => ({ t: a.t.clone().lerp(b.t, k), az: lerp(a.az, b.az, k), el: lerp(a.el, b.el, k), h: Math.exp(lerp(Math.log(a.h), Math.log(b.h), k)), fov: lerp(a.fov, b.fov, k) });

export class Rig {
  constructor(tweens) {
    this.cam = new PerspectiveCamera(24, 1, .1, 400); this.cam.matrixAutoUpdate = false;
    this.tw = tweens; this.W = this.H = 1; this.pads = { left: 0, top: 0, right: 0, bottom: 0 };
    this.cur = { t: V(), az: 0, el: 48 * RAD, h: 40, fov: 24 }; this.goal = clone(this.cur);
    this.fp = 0; this.look = { eye: V(), yaw: 0, pitch: 0, fov: 73.74 }; this.lookGoal = { yaw: 0, pitch: 0, fov: 73.74 };
    this.freeCentre = false; this.radius = 30; this.jx = this.jy = 0;
  }
  // The rectangle of the canvas that the UI leaves free.
  free(p = this.pads) {
    const w = Math.max(60, this.W - p.left - p.right), h = Math.max(60, this.H - p.top - p.bottom);
    return { w, h, cx: p.left + w / 2, cy: p.top + h / 2 };
  }
  // Smallest framing that holds every point, seen from az/el, with the target sliding on the plane y = level.
  fit(points, { az, el, fov, pads = this.pads, fill = 1, level = 0, minH = 0, noSlide = false }) {
    const { f, r, u } = basis(az, el), R = this.free(pads), t = V(), d = V(); let h = 40;
    for (const p of points) t.add(p); t.multiplyScalar(1 / points.length);
    for (let i = 0; i < 14; i++) {
      const D = h / 2 / Math.tan(fov * RAD / 2), k = this.H / h; let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (const p of points) { d.subVectors(p, t); const s = k * D / Math.max(.2 * D, D + d.dot(f)), x = d.dot(r) * s, y = d.dot(u) * s; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      t.addScaledVector(r, (x0 + x1) / 2 / k).addScaledVector(u, (y0 + y1) / 2 / k);
      if (!noSlide) t.addScaledVector(f, (level - t.y) / f.y);
      h *= Math.max((x1 - x0) / (R.w * fill), (y1 - y0) / (R.h * fill)) ** .9; h = Math.max(h, minH * this.H / R.h);
    }
    return { t, az, el, h, fov };
  }
  to(pose, ms, fn = ease.io, done, delay = 0) {
    const a = clone(this.cur); this.goal = clone(pose); const d = wrap(pose.az - a.az), half = Math.abs(d) > Math.PI - 1e-3; this.goal.az = a.az + (half ? Math.PI * (this.way = -(this.way || -1)) : d); // the same direction, counted from where the camera is, or it would go on to turn a full circle afterwards. Half turns go there one way and come back the other
    this.tw.run('cam', ms, k => { this.cur = mix(a, this.goal, k); }, { fn, done, delay, real: delay > 0 });
  }
  grab() { if (this.tw.has('cam')) { this.tw.stop('cam'); this.goal = clone(this.cur); } }
  // Eases towards the goal; returns true while still moving.
  damp(dt) {
    let busy = false;
    if (!this.tw.has('cam')) {
      const k = 1 - Math.exp(-dt / 70), a = this.cur, b = this.goal;
      const e = a.t.distanceTo(b.t) / a.h + Math.abs(a.az - b.az) + Math.abs(a.el - b.el) + Math.abs(a.h / b.h - 1);
      if (e > 4e-4) { a.t.lerp(b.t, k); a.az = lerp(a.az, b.az, k); a.el = lerp(a.el, b.el, k); a.h = Math.exp(lerp(Math.log(a.h), Math.log(b.h), k)); busy = true; } else if (e > 0) { this.cur = clone(b); }
    }
    if (this.fp > 0) {
      const k = 1 - Math.exp(-dt / 45), a = this.look, b = this.lookGoal, e = Math.abs(a.yaw - b.yaw) + Math.abs(a.pitch - b.pitch) + Math.abs(a.fov - b.fov) * .02;
      if (e > 2e-4) { a.yaw = lerp(a.yaw, b.yaw, k); a.pitch = lerp(a.pitch, b.pitch, k); a.fov = lerp(a.fov, b.fov, k); busy = true; }
    }
    return busy;
  }
  setLook(eye, yaw, pitch) { this.look.eye.copy(eye); this.look.yaw = this.lookGoal.yaw = yaw * RAD; this.look.pitch = this.lookGoal.pitch = pitch * RAD; this.look.fov = this.lookGoal.fov = 73.74; }
  lookDir(l = this.look) { return new Vector3(Math.cos(l.yaw) * Math.cos(l.pitch), -Math.sin(l.pitch), -Math.sin(l.yaw) * Math.cos(l.pitch)); }
  update() {
    const c = this.cam, p = this.cur, m = new Matrix4(), q = new Quaternion(), { f, r, u } = basis(p.az, p.el), D = p.h / 2 / Math.tan(p.fov * RAD / 2);
    m.makeBasis(r, u, f.clone().negate()); q.setFromRotationMatrix(m);
    const pos = p.t.clone().addScaledVector(f, -D); let fov = p.fov, near = Math.max(D * .04, D - this.radius * 1.5), far = D + this.radius * 2.2;
    const R = this.free(); let ox = R.cx - this.W / 2, oy = R.cy - this.H / 2;
    if (this.fp > 0) {
      const k = this.fp, d = this.lookDir(), fr = new Vector3(Math.sin(this.look.yaw), 0, Math.cos(this.look.yaw)), fu = V().crossVectors(fr, d);
      const q2 = new Quaternion().setFromRotationMatrix(m.makeBasis(fr, fu, d.clone().negate()));
      q.slerp(q2, ease.io(clamp(k * 1.15 - .1, 0, 1))); pos.lerp(this.look.eye, k); fov = lerp(fov, this.look.fov, k * k);
      near = k > .999 ? .045 : lerp(near, .05, Math.min(1, k * 1.6)); far = this.radius * 5;
      if (!this.freeCentre) { ox *= 1 - k; oy *= 1 - k; }
    }
    c.matrix.compose(pos, q, new Vector3(1, 1, 1)); c.matrixWorld.copy(c.matrix); c.matrixWorldInverse.copy(c.matrix).invert(); c.position.copy(pos);
    c.fov = fov; c.aspect = this.W / this.H; c.near = near; c.far = far; c.updateProjectionMatrix();
    // shift the lens so the target sits in the middle of the free area, without tilting the view
    const e = c.projectionMatrix.elements; e[8] = -2 * (ox + this.jx) / this.W; e[9] = 2 * (oy + this.jy) / this.H;
    c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
    this.px = 2 * Math.tan(fov * RAD / 2) / this.H; this.centre = { x: this.W / 2 + ox, y: this.H / 2 + oy };
    this.unitPx = p.h / this.H; // scene units per CSS pixel at the target
  }
  project(v, out = V()) { out.copy(v).applyMatrix4(this.cam.matrixWorldInverse); const z = -out.z; out.applyMatrix4(this.cam.projectionMatrix); out.x = (out.x * .5 + .5) * this.W; out.y = (.5 - out.y * .5) * this.H; out.z = z; return out; }
  // The line of sight through a pixel, for the goal pose. d is as long as the way to the target, straight ahead.
  ray(x, y) {
    const p = this.goal, { f, r, u } = basis(p.az, p.el), D = p.h / 2 / Math.tan(p.fov * RAD / 2), R = this.free(), k = p.h / this.H;
    const d = f.clone().multiplyScalar(D).addScaledVector(r, (x - R.cx) * k).addScaledVector(u, (R.cy - y) * k), o = p.t.clone().addScaledVector(f, -D);
    return { o, d };
  }
  // Point under a pixel on the horizontal plane y. None near the horizon, where a pixel is worth too much ground.
  under(x, y, level, far = 6) { const { o, d } = this.ray(x, y), s = (level - o.y) / d.y; return s > 0 && s < far ? o.addScaledVector(d, s) : null; }
  // Takes hold of a point of the map: the target moves along the line of sight to the height of that point, which changes nothing on
  // screen, and from then on zooming, turning and tilting around it are exact.
  take(a) {
    const p = this.goal, { f } = basis(p.az, p.el), D = p.h / 2 / Math.tan(p.fov * RAD / 2), s = (a.y - p.t.y) / f.y;
    if (D + s > D * .02) { p.t.addScaledVector(f, s); p.h *= (D + s) / D; } this.cur = clone(p); this.from = clone(p); this.held = a.clone();
  }
  // Puts the held point under a pixel, with the zoom, turn and tilt since take(). No easing: the map is stuck to the fingers.
  place(x, y, zoom, turn, tilt, lim) {
    const p = this.goal, a = this.from, b = this.cur;
    p.h = clamp(a.h / zoom, Math.min(lim.minH, a.h), Math.max(lim.maxH, a.h)); p.az = a.az + turn; if (tilt) p.el = clamp(a.el + tilt, 14 * RAD, 89.5 * RAD);
    const q = this.under(x, y, this.held.y, 3.5); if (q) { const X = Math.max(lim.x, Math.abs(a.t.x)), Z = Math.max(lim.z, Math.abs(a.t.z)); p.t.x = clamp(p.t.x + this.held.x - q.x, -X, X); p.t.z = clamp(p.t.z + this.held.z - q.z, -Z, Z); }
    const go = Math.abs(p.t.x - b.t.x) + Math.abs(p.t.z - b.t.z) > p.h * 1e-6 || p.h !== b.h || p.az !== b.az || p.el !== b.el; this.cur = clone(p); return go;
  }
  panBy(dx, dy) {
    const p = this.goal, { r, u } = basis(p.az, p.el), k = p.h / this.H, up = new Vector3(u.x, 0, u.z).normalize();
    p.t.addScaledVector(r, -dx * k).addScaledVector(up, dy * k / Math.max(.45, Math.sin(p.el)));
  }
  bound(lim) { const p = this.goal; p.h = clamp(p.h, lim.minH, lim.maxH); p.el = clamp(p.el, 14 * RAD, 89.5 * RAD); p.t.x = clamp(p.t.x, -lim.x, lim.x); p.t.z = clamp(p.t.z, -lim.z, lim.z); }
}

// Mouse, wheel and keys; fingers and pens are in touch.js. Calls back into the scene so it can react (pick, hover, moved).
export function attachInput(canvas, labels, h) {
  let down = null; const ac = new AbortController(), o = { signal: ac.signal };
  const at = e => { const r = canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  canvas.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse' || e.button > 2) return; const p = at(e); try { canvas.setPointerCapture(e.pointerId); } catch {}
    down = { ...p, x0: p.x, y0: p.y, moved: false, pan: e.button === 2 || e.button === 1 || e.shiftKey };
    if (e.button === 1) e.preventDefault();
  }, o);
  canvas.addEventListener('mousedown', e => { if (down) down.again = e.detail > 1; }, o); // the browser knows a double click, however late a busy page hears of it
  canvas.addEventListener('pointermove', e => {
    if (e.pointerType === 'touch' || e.pointerType === 'pen' && e.buttons) return; const p = at(e); if (!down || e.pointerType !== 'mouse') { h.hover(p); return; }
    const dx = p.x - down.x, dy = p.y - down.y; down.x = p.x; down.y = p.y;
    if (!down.moved && Math.hypot(p.x - down.x0, p.y - down.y0) < 4) return;
    if (!down.moved) { down.moved = true; h.hover(null); }
    down.pan ? h.pan(dx, dy) : h.orbit(dx, dy);
  }, o);
  const up = e => {
    if (e.pointerType !== 'mouse') return; if (down && !down.moved && e.type === 'pointerup' && !down.pan) h.click(at(e), down.again);
    down = null;
  };
  canvas.addEventListener('pointerup', up, o); canvas.addEventListener('pointercancel', up, o);
  canvas.addEventListener('pointerleave', () => { if (!down) h.hover(null); }, o);
  canvas.addEventListener('contextmenu', e => e.preventDefault(), o);
  const wheel = e => { if (e.target !== canvas && !e.target.closest?.('.mk')) return; e.preventDefault(); const p = at(e), dy = e.deltaY * (e.deltaMode === 1 ? 30 : e.deltaMode === 2 ? 400 : 1); h.zoomAt(p.x, p.y, Math.exp(-clamp(dy, -240, 240) * (e.ctrlKey ? .008 : .0016))); };
  canvas.addEventListener('wheel', wheel, { ...o, passive: false }); labels && labels.addEventListener('wheel', wheel, { ...o, passive: false });
  canvas.addEventListener('keydown', e => {
    const k = { ArrowLeft: [-40, 0], ArrowRight: [40, 0], ArrowUp: [0, -30], ArrowDown: [0, 30] }[e.key];
    if (k && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); e.shiftKey ? h.pan(-k[0], -k[1]) : h.orbit(k[0], k[1]); } else if (e.key === '+' || e.key === '=') h.zoom(1.25); else if (e.key === '-') h.zoom(.8);
  }, o);
  return () => ac.abort();
}
