import { Vector3 } from 'three';
export const S = 0.01, RAD = Math.PI / 180;
// Game units (x east, y north, z up) to scene units (y up).
export const g2w = (x, y, z, v = new Vector3()) => v.set(x * S, z * S, -y * S);
export const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
export const lerp = (a, b, t) => a + (b - a) * t;
export const wrap = a => { a = (a + Math.PI) % (2 * Math.PI); return a < 0 ? a + Math.PI : a - Math.PI; };
export const ease = {
  io: t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2,
  out: t => 1 - (1 - t) ** 4,
  soft: t => t * t * (3 - 2 * t),
  back: t => 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2,
};

// A small tween list. Each tween belongs to a slot; starting a new one in a slot replaces the old one.
export class Tweens {
  constructor(wake) { this.m = new Map(); this.wake = wake; this.instant = false; }
  // real: keeps to real time also when frames are slow, from the third one on: until then the model is still being set up
  run(slot, ms, step, { fn = ease.io, delay = 0, real = false, done } = {}) {
    if (this.instant) ms = delay = 0;
    this.stop(slot);
    if (ms <= 0 && delay <= 0) { step(1); done && done(); this.wake(); return; }
    this.m.set(slot, { t: -delay, ms, step, fn, real, n: 0, done }); this.wake();
  }
  has(slot) { return this.m.has(slot); }
  stop(slot) { this.m.delete(slot); }
  tick(dt, raw = dt) {
    for (const [k, w] of [...this.m]) {
      if (this.m.get(k) !== w) continue;
      w.t += w.real && w.n++ > 1 ? Math.min(raw, 250) : dt; if (w.t < 0) continue;
      const u = Math.min(1, w.t / w.ms); w.step(w.fn(u), u);
      if (u >= 1 && this.m.get(k) === w) { this.m.delete(k); w.done && w.done(); }
    }
    return this.m.size > 0;
  }
}
