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
const mix = (a, b, k) => ({ t: a.t.clone().lerp(b.t, k), az: a.az + wrap(b.az - a.az) * k, el: lerp(a.el, b.el, k), h: Math.exp(lerp(Math.log(a.h), Math.log(b.h), k)), fov: lerp(a.fov, b.fov, k) });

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
  to(pose, ms, fn = ease.io, done) {
    const a = clone(this.cur); this.goal = clone(pose);
    this.tw.run('cam', ms, k => { this.cur = mix(a, this.goal, k); }, { fn, done });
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
  // Point under a pixel on the horizontal plane y, for the goal pose.
  under(x, y, level) {
    const p = this.goal, { f, r, u } = basis(p.az, p.el), D = p.h / 2 / Math.tan(p.fov * RAD / 2), R = this.free(), k = p.h / this.H;
    const d = f.clone().multiplyScalar(D).addScaledVector(r, (x - R.cx) * k).addScaledVector(u, (R.cy - y) * k), o = p.t.clone().addScaledVector(f, -D);
    const s = (level - o.y) / d.y; return s > 0 && s < 6 ? o.addScaledVector(d, s) : null;
  }
  panBy(dx, dy) {
    const p = this.goal, { r, u } = basis(p.az, p.el), k = p.h / this.H, up = new Vector3(u.x, 0, u.z).normalize();
    p.t.addScaledVector(r, -dx * k).addScaledVector(up, dy * k / Math.max(.45, Math.sin(p.el)));
  }
  bound(lim) { const p = this.goal; p.h = clamp(p.h, lim.minH, lim.maxH); p.el = clamp(p.el, 14 * RAD, 89.5 * RAD); p.t.x = clamp(p.t.x, -lim.x, lim.x); p.t.z = clamp(p.t.z, -lim.z, lim.z); }
}

// Pointer, touch and wheel input. Calls back into the scene so it can react (pick, hover, moved).
export function attachInput(canvas, labels, h) {
  const pts = new Map(); let down = null, pinch = null; const ac = new AbortController(), o = { signal: ac.signal };
  const at = e => { const r = canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const two = () => { const [a, b] = [...pts.values()]; return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.hypot(a.x - b.x, a.y - b.y) }; };
  canvas.style.touchAction = 'pan-y';
  canvas.addEventListener('pointerdown', e => {
    if (e.button > 2) return; const p = at(e); pts.set(e.pointerId, p); if (e.pointerType !== 'touch') { try { canvas.setPointerCapture(e.pointerId); } catch {} }
    if (pts.size === 1) down = { ...p, x0: p.x, y0: p.y, moved: false, pan: e.button === 2 || e.button === 1 || e.shiftKey, touch: e.pointerType === 'touch', id: e.pointerId };
    else if (pts.size === 2) { pinch = two(); if (down) down.moved = true; }
    if (e.button === 1) e.preventDefault();
  }, o);
  canvas.addEventListener('pointermove', e => {
    const p = at(e), q = pts.get(e.pointerId);
    if (!q) { if (e.pointerType !== 'touch') h.hover(p); return; }
    const dx = p.x - q.x, dy = p.y - q.y; pts.set(e.pointerId, p);
    if (pts.size === 2) { const n = two(); h.pan(n.x - pinch.x, n.y - pinch.y); if (pinch.d > 8) h.zoomAt(n.x, n.y, n.d / pinch.d); pinch = n; return; }
    if (!down) return;
    if (!down.moved && Math.hypot(p.x - down.x0, p.y - down.y0) < (down.touch ? 9 : 4)) return;
    if (!down.moved) { down.moved = true; h.hover(null); if (down.touch) try { canvas.setPointerCapture(e.pointerId); } catch {} }
    down.pan ? h.pan(dx, dy) : h.orbit(dx, dy);
  }, o);
  const up = e => {
    const had = pts.delete(e.pointerId);
    if (pts.size === 1) { const [[id, p]] = pts; down = { ...p, x0: p.x, y0: p.y, moved: true, pan: false, touch: true, id }; pinch = null; return; }
    if (had && down && !down.moved && e.type === 'pointerup' && !down.pan) h.click(at(e), down.touch);
    down = null; pinch = null;
  };
  canvas.addEventListener('pointerup', up, o); canvas.addEventListener('pointercancel', up, o);
  canvas.addEventListener('pointerleave', e => { if (!pts.size) h.hover(null); }, o);
  canvas.addEventListener('contextmenu', e => e.preventDefault(), o);
  // two fingers belong to the model, one vertical finger belongs to the page
  for (const t of ['touchstart', 'touchmove']) canvas.addEventListener(t, e => { if (e.touches.length > 1 && e.cancelable) e.preventDefault(); }, { ...o, passive: false });
  const wheel = e => { if (e.target !== canvas && !e.target.closest?.('.mk')) return; e.preventDefault(); const p = at(e), dy = e.deltaY * (e.deltaMode === 1 ? 30 : e.deltaMode === 2 ? 400 : 1); h.zoomAt(p.x, p.y, Math.exp(-clamp(dy, -240, 240) * (e.ctrlKey ? .008 : .0016))); };
  canvas.addEventListener('wheel', wheel, { ...o, passive: false }); labels && labels.addEventListener('wheel', wheel, { ...o, passive: false });
  canvas.addEventListener('keydown', e => {
    const k = { ArrowLeft: [-40, 0], ArrowRight: [40, 0], ArrowUp: [0, -30], ArrowDown: [0, 30] }[e.key];
    if (k && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); e.shiftKey ? h.pan(-k[0], -k[1]) : h.orbit(k[0], k[1]); } else if (e.key === '+' || e.key === '=') h.zoom(1.25); else if (e.key === '-') h.zoom(.8);
  }, o);
  return () => ac.abort();
}
