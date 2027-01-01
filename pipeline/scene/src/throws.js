// Throws: arcs, marks, projectile and landing effects.
import { AddEquation, BufferAttribute, BufferGeometry, CatmullRomCurve3, Color, CustomBlending, DoubleSide, DynamicDrawUsage, FrontSide, BackSide, GreaterDepth, Group, IcosahedronGeometry, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, Matrix4, Mesh, OneFactor, OneMinusSrcAlphaFactor, Quaternion, ShaderMaterial, Vector3, Vector4 } from 'three';
import * as X from './shaders.js';
import { S, clamp } from './util.js';
import { FireVolume, SmokeVolume, retire } from './volumes.js';

export const COL = { smoke: new Color('#ffffff'), molotov: new Color('#d9623f'), flash: new Color('#e8cf7a'), he: new Color('#7fae8b') };
export const RADIUS = { smoke: 144, molotov: 120, flash: 60, he: 60 };
const KIND = { smoke: 1, molotov: 2, flash: 3, he: 4 };
export const PM = { blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, blendSrcAlpha: OneFactor, blendDstAlpha: OneMinusSrcAlphaFactor, transparent: false };
const U = value => ({ value });
const fin = (env, fs) => env.finish ? env.finish(fs) : fs; // on a tablet every shader that draws to the page also does the last colour step itself
export const rnd = seed => () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };

// The recorded path was sampled every 6 ticks and thinned to 26 points; this gives back the time of each point.
function times(n, fly) {
  const src = Math.max(n, Math.ceil(fly * 64 / 6 - 1e-6) + 1), t = [];
  for (let i = 0; i < n; i++) t.push(Math.min(fly, Math.round(i * (src - 1) / (n - 1)) * 6 / 64));
  t[n - 1] = fly; for (let i = 1; i < n; i++) if (t[i] <= t[i - 1]) t[i] = t[i - 1] + 1e-4; return t;
}
export function samplePath(L, toWorld) {
  const P = [], n = L.path.length / 3 | 0;
  for (let i = 0; i < n; i++) P.push(toWorld(L.path[i * 3], L.path[i * 3 + 1], L.path[i * 3 + 2]));
  if (n < 2) P.push(P[0].clone().add(new Vector3(0, .01, 0)));
  const fly = L.fly || 1.5, T = times(P.length, fly), pts = [], ts = [];
  // smooth between bounces, sharp at them
  const cut = [0]; for (let i = 1; i < P.length - 1; i++) { const a = P[i].clone().sub(P[i - 1]), b = P[i + 1].clone().sub(P[i]); if (a.angleTo(b) > .62) cut.push(i); } cut.push(P.length - 1);
  for (let c = 0; c < cut.length - 1; c++) {
    const a = cut[c], b = cut[c + 1], seg = P.slice(a, b + 1), curve = seg.length > 2 ? new CatmullRomCurve3(seg, false, 'centripetal') : null;
    for (let i = a; i < b; i++) { const m = clamp(Math.ceil(P[i].distanceTo(P[i + 1]) / .28), 1, 10);
      for (let j = 0; j < m; j++) { const u = j / m; pts.push(curve ? curve.getPoint((i - a + u) / (b - a)) : P[i].clone().lerp(P[i + 1], u)); ts.push(T[i] + (T[i + 1] - T[i]) * u); } }
  }
  pts.push(P[P.length - 1].clone()); ts.push(fly);
  return { pts, ts, fly };
}
export function tube(pts, ts, fly, sides = 6) {
  const n = pts.length, pos = new Float32Array(n * sides * 3), off = new Float32Array(n * sides * 3), at = new Float32Array(n * sides * 2), idx = [];
  const nor = new Vector3(), t = new Vector3(), b = new Vector3(), v = new Vector3(); let len = 0;
  for (let i = 0; i < n; i++) {
    t.subVectors(pts[Math.min(n - 1, i + 1)], pts[Math.max(0, i - 1)]).normalize(); if (!t.lengthSq()) t.set(0, 1, 0);
    if (!i) nor.set(Math.abs(t.y) > .9 ? 1 : 0, Math.abs(t.y) > .9 ? 0 : 1, 0);
    nor.addScaledVector(t, -nor.dot(t)); if (nor.lengthSq() < 1e-6) nor.set(t.y, -t.x, 0); nor.normalize(); b.crossVectors(t, nor); if (i) len += pts[i].distanceTo(pts[i - 1]);
    for (let k = 0; k < sides; k++) { const a = k / sides * Math.PI * 2, o = i * sides + k; v.copy(nor).multiplyScalar(Math.cos(a)).addScaledVector(b, Math.sin(a)); pts[i].toArray(pos, o * 3); v.toArray(off, o * 3); at[o * 2] = ts[i] / fly; at[o * 2 + 1] = len;
      if (i < n - 1) { const k2 = (k + 1) % sides, p = o, q = i * sides + k2; idx.push(p, q, p + sides, q, q + sides, p + sides); } }
  }
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(pos, 3)); g.setAttribute('aOff', new BufferAttribute(off, 3)); g.setAttribute('aT', new BufferAttribute(at, 2)); g.setIndex(idx); g.userData.len = len; return g;
}
const tubeMat = (o, u, env) => new ShaderMaterial({ vertexShader: X.TUBE_VS, fragmentShader: env ? fin(env, X.TUBE_FS) : X.TUBE_FS, ...PM, depthWrite: false, side: FrontSide, ...o, uniforms: { uR: U(1), uPx: u.px, uTaper: U(1), uMinR: U(0), uCol: u.line, uA: U(1), uHead: U(2), uAhead: U(0), uDash: U(0), uFrom: U(-1), uSoft: U(0), ...o.uniforms } });

export class Arc {
  constructor(L, env) {
    Object.assign(this, samplePath(L, env.toWorld)); this.L = L; this.id = L.id; this.env = env; this.scr = new Float32Array(this.pts.length * 2);
    this.geo = tube(this.pts, this.ts, this.fly); this.group = new Group(); this.v = { a: 0, w: 1, q: 0 };
    this.halo = new Mesh(this.geo, tubeMat({ side: BackSide, uniforms: { uCol: env.u.casing, uSoft: U(1) } }, env.u, env)); this.halo.renderOrder = 20;
    this.line = new Mesh(this.geo, tubeMat({ depthWrite: true }, env.u, env)); this.line.renderOrder = 21;
    this.back = new Mesh(this.geo, tubeMat({ depthFunc: GreaterDepth }, env.u, env)); this.back.renderOrder = 19;
    this.under = new Mesh(this.geo, tubeMat({ side: BackSide, depthFunc: GreaterDepth, uniforms: { uCol: env.u.casing, uSoft: U(1) } }, env.u, env)); this.under.renderOrder = 18;
    this.cast = new Mesh(this.geo, tubeMat({ depthWrite: true, uniforms: { uR: U(0), uMinR: U(.035) } }, env.u)); this.cast.visible = false;
    for (const m of [this.halo, this.line, this.back, this.under, this.cast]) m.frustumCulled = false;
    this.group.add(this.halo, this.line, this.under, this.back); this.head = 2; this.ahead = 0;
  }
  // a: opacity, w: width in px, q: how much of the pale casing to show
  style(a, w, q) { this.v.a = a; this.v.w = w; this.v.q = q; }
  sync(show, unitPx, sel) {
    const { a, w, q } = this.v, A = a * show, set = (m, r, al, dash) => { const u = m.material.uniforms; u.uR.value = r; u.uA.value = al; u.uHead.value = this.head; u.uAhead.value = this.ahead; u.uDash.value = dash; m.visible = al > .01; };
    set(this.halo, w / 2 + 2.2 + w * .4, A * .75 * q, 0); set(this.line, w / 2, A, 0); const D = Math.max(.02, unitPx * 9); set(this.back, w / 2 * (sel ? .92 : .8), A * (sel ? .85 : .42), D); set(this.under, w / 2 + 2, sel ? A * .5 : 0, 0);
    this.cast.material.uniforms.uA.value = 1; this.cast.material.uniforms.uHead.value = this.head; this.cast.material.uniforms.uAhead.value = this.ahead > .3 ? 1 : 0;
  }
  at(t, out) { const T = this.ts; let i = 1; while (i < T.length - 1 && T[i] < t) i++; return out.lerpVectors(this.pts[i - 1], this.pts[i], clamp((t - T[i - 1]) / (T[i] - T[i - 1] || 1), 0, 1)); }
  dispose() { this.geo.dispose(); for (const m of [this.halo, this.line, this.back, this.under, this.cast]) m.material.dispose(); }
}

// All small constant-size marks in one instanced draw.
export class Marks {
  constructor(env, max = 400) {
    const g = new InstancedBufferGeometry(); g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
    const A = (n, k) => { const a = new InstancedBufferAttribute(new Float32Array(max * k), k); a.setUsage(DynamicDrawUsage); g.setAttribute(n, a); return a; };
    this.p = A('iPos', 3); this.c = A('iCol', 4); this.s = A('iShape', 3); this.max = max; this.n = 0; this.geo = g;
    this.mesh = new Mesh(g, new ShaderMaterial({ vertexShader: X.MARK_VS, fragmentShader: fin(env, X.MARK_FS), ...PM, depthTest: false, depthWrite: false, uniforms: { uPx: env.u.px, uInk: env.u.casing, uFillC: env.u.casing } })); this.mesh.frustumCulled = false; this.mesh.renderOrder = 30;
  }
  begin() { this.n = 0; }
  add(p, kind, r, col, a) { if (this.n >= this.max || a < .01) return; const i = this.n++; this.p.setXYZ(i, p.x, p.y, p.z); this.c.setXYZW(i, col.r, col.g, col.b, a); this.s.setXYZ(i, kind, r, 0); }
  end() { this.geo.instanceCount = this.n; this.mesh.visible = this.n > 0; for (const a of [this.p, this.c, this.s]) a.needsUpdate = true; }
  dispose() { this.geo.dispose(); this.mesh.material.dispose(); }
}
export const markKind = t => KIND[t] || 1;

// A disc that follows the floor. aP = unit disc position and an inside flag that drops where a wall stands.
export function disc(centre, r, floorAt, rings = 14, segs = 64) {
  const pos = [], aP = [], idx = [], y0 = centre.y;
  for (let i = 0; i <= rings; i++) for (let j = 0; j <= segs; j++) {
    const a = j / segs * Math.PI * 2, k = i / rings, x = Math.cos(a) * k, z = Math.sin(a) * k, X = centre.x + x * r, Z = centre.z + z * r;
    let y = floorAt(X, Z, y0), inside = 1; if (y == null || y < y0 - 1.6) { y = y0; inside = 0; } else if (y > y0 + .34) { y = y0; inside = 0; }
    pos.push(X, y + .012, Z); aP.push(x, z, inside);
    if (i < rings && j < segs) { const o = i * (segs + 1) + j; idx.push(o, o + 1, o + segs + 1, o + 1, o + segs + 2, o + segs + 1); }
  }
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3)); g.setAttribute('aP', new BufferAttribute(new Float32Array(aP), 3)); g.setIndex(idx); return g;
}
const decal = (env, geo, mode, col, col2, order) => { const m = new Mesh(geo, new ShaderMaterial({ vertexShader: X.DECAL_VS, fragmentShader: fin(env, X.DECAL_FS), ...PM, depthWrite: false, side: DoubleSide, uniforms: { uCol: U(col), uCol2: U(col2 || col), uA: U(1), uMode: U(mode), uGrowR: U(1) } })); m.frustumCulled = false; m.renderOrder = order; return m; };

export const PUFFS = 15;
function puffs(c, floorAt, seed) {
  const r = rnd(seed), out = [], R = RADIUS.smoke * S, put = (a, d, y, w) => {
    // stop at walls: walk outwards and stay on the open side
    let k = 0; const x = Math.cos(a), z = Math.sin(a); for (let s = .06; s <= d; s += .06) { const f = floorAt(c.x + x * s, c.z + z * s, c.y); if (f != null && f > c.y + .7) break; k = s; }
    if (k < d * .3) w *= .8; out.push({ p: new Vector3(c.x + x * k, c.y + y, c.z + z * k), r: w, d: k });
  };
  put(0, 0, .5, .72);
  for (let i = 0; i < 7; i++) put((i + r() * .5) / 7 * Math.PI * 2, R * (.60 + r() * .04), .36 + r() * .12, R * (.36 + r() * .035));
  for (let i = 0; i < 5; i++) put((i + .5 + r() * .5) / 5 * Math.PI * 2, R * (.34 + r() * .08), .80 + r() * .16, R * (.34 + r() * .06));
  put(r() * 6.28, .12, 1.12, .42); put(r() * 6.28, .5, 1.02, .34); return out;
}

export class Effect {
  constructor(L, env) {
    this.L = L; this.type = L.type; this.env = env; this.group = new Group(); this.cast = new Group(); this.k = 0; this.res = []; const own = x => (this.res.push(x), x);
    const c = this.c = env.toWorld(...L.land), fl = env.floorAt(c.x, c.z, c.y); this.floor = fl != null && Math.abs(fl - c.y) < 1.2 && fl < c.y + .4 ? fl : c.y - .02;
    const base = new Vector3(c.x, this.floor, c.z), C = COL[this.type];
    if (this.type === 'smoke') {
      const g = own(disc(base, 2.1, env.floorAt, 12, 48)); this.shade = decal(env, g, 1, new Color(.02, .02, .03), null, 10); own(this.shade.material);
      this.puffs = puffs(base, env.floorAt, 7); this.uP = this.puffs.map(() => new Vector4(0, 0, 0, 0));
      const at = env.levelAt(base.x, base.z, base.y), mid = base.clone().add(new Vector3(0, .7, 0)), o = { ...PM, side: BackSide, depthTest: true, depthWrite: true };
      if (env.fast) this.vol = own(new SmokeVolume(env, this.puffs, new Vector3(base.x, this.floor + .15, base.z), mid, this.floor, at, this.uP));
      const mat = this.vol ? this.keep(this.vol.material(X.SMOKE_VS, o, { uA: U(1) })) : own(new ShaderMaterial({ vertexShader: X.SMOKE_VS, fragmentShader: X.SMOKE_FS, defines: { ...env.defines, PUFFS, ...(at.bounce && { BOUNCE: 1 }) }, ...o, uniforms: { ...env.u.light, ...at.bounce, uPuff: U(this.uP), uC: U(mid), uA: U(1), uK: U(1), uFloor: U(this.floor), uVP: env.u.vp, uRoom: env.u.room, tSky: at.tSky, uSkyAt: at.skyAt } }));
      this.body = new Mesh(this.vol ? this.vol.geo : own(new IcosahedronGeometry(2.4, 2)), mat); this.body.position.copy(this.vol ? this.vol.centre : mid); this.body.frustumCulled = !!this.vol; this.body.renderOrder = 15;
      this.inst = new InstancedMesh(own(new IcosahedronGeometry(1, 2)), env.instDepth, PUFFS); own(this.inst); this.inst.frustumCulled = false; this.cast.add(this.inst); this.group.add(this.shade, this.body);
    } else if (this.type === 'molotov') {
      const g = own(disc(base, 1.32, env.floorAt, 16, 72)); this.pool = decal(env, g, 2, new Color('#3a1a12'), new Color('#7c2f1c'), 10); own(this.pool.material); this.shade = decal(env, g, 1, new Color(.12, .02, .0), null, 9); own(this.shade.material); this.shade.scale.setScalar(1);
      const lv = env.levelAt(base.x, base.z, base.y);
      const o = { ...PM, side: BackSide, depthWrite: true }, hue = { uCol: U(new Color('#d9623f')), uCol2: U(new Color('#f6c795')), uA: U(1) };
      if (env.fast) this.vol = own(new FireVolume(env, base.clone(), RADIUS.molotov * S, lv));
      const mat = this.vol ? this.keep(this.vol.material(X.SMOKE_VS, o, hue)) : own(new ShaderMaterial({ vertexShader: X.SMOKE_VS, fragmentShader: X.FIRE_FS, defines: { ...env.defines }, ...o, uniforms: { ...env.u.light, uC: U(base.clone()), ...hue, uK: U(0), uRad: U(RADIUS.molotov * S), uSize: lv.size, tHigh: lv.tHigh, uVP: env.u.vp } }));
      this.inst = new Mesh(this.vol ? this.vol.geo : own(new IcosahedronGeometry(2.1, 1)), mat); this.inst.position.copy(this.vol ? this.vol.centre : base); this.inst.frustumCulled = !!this.vol; this.inst.renderOrder = 15; this.group.add(this.shade, this.pool, this.inst);
    } else {
      // a faceted burst: every face of a ball pulled out to a point
      const src = new IcosahedronGeometry(1, this.type === 'flash' ? 0 : 1), p = src.attributes.position, out = [], a = new Vector3(), b = new Vector3(), d = new Vector3(), m = new Vector3(), r = rnd(5), flash = this.type === 'flash';
      const tri = (x, y, z) => out.push(...x.toArray(), ...y.toArray(), ...z.toArray());
      for (let i = 0; i < p.count; i += 3) { a.fromBufferAttribute(p, i).setLength(flash ? .26 : .5); b.fromBufferAttribute(p, i + 1).setLength(flash ? .26 : .5); d.fromBufferAttribute(p, i + 2).setLength(flash ? .26 : .5); m.copy(a).add(b).add(d).setLength(flash ? .95 + r() * .3 : .74 + r() * .3); tri(a, b, m); tri(b, d, m); tri(d, a, m); } src.dispose();
      const geo = own(new BufferGeometry()); geo.setAttribute('position', new BufferAttribute(new Float32Array(out), 3)); geo.computeVertexNormals();
      const mat = own(new ShaderMaterial({ vertexShader: X.SOLID_VS, fragmentShader: fin(env, X.SOLID_FS), defines: { ...env.defines }, ...PM, depthWrite: true, uniforms: { ...env.u.light, uCol: U(C), uCol2: U(C), uA: U(1), uFlame: U(0), uGrowR: U(1) } }));
      this.body = new Mesh(geo, mat); this.body.position.copy(c).y = Math.max(c.y, this.floor + .3); this.body.rotation.set(.35, .6, .2); this.body.frustumCulled = false; this.body.renderOrder = 15; this.group.add(this.body);
      this.castM = new Mesh(geo, env.meshDepth); this.castM.frustumCulled = false; this.cast.add(this.castM);
    }
    if (this.vol) (this.type === 'smoke' ? this.body : this.inst).onBeforeRender = () => this.prepare(); // only works when prepare was not called in time
    this.set(0);
  }
  keep(mat) { this.res.push({ dispose: () => retire(this.env, this.type, mat) }); return mat; }
  // Tablets: works out the stored shape and light again where something changed. Call it before a frame is drawn, after the shadow map; it costs nothing when all is as it was.
  prepare() { if (this.vol && this.group.visible) this.vol.prepare(this.stood >= 1); }
  relight() { if (this.vol) this.vol.light = true; }
  rebake() { if (this.vol) this.vol.shape = this.vol.light = true; }
  // Shows the effect through whatever covers it, so a landing under the upper storey is never lost.
  through(on) { if (on === this.seen) return; this.seen = on; for (const m of [this.body, this.inst, this.pool, this.shade]) if (m && m.parent === this.group) m.material.depthTest = !on; this.set(this.k, this.a); }
  // k: 0..1, how far the effect has opened
  set(k, a = 1) {
    this.k = k; this.a = a; if (this.seen) a *= .82; this.group.visible = this.cast.visible = k > .001 && a > .01; const m = new Matrix4(), q = new Quaternion(), s = new Vector3(), v = new Vector3();
    if (this.type === 'smoke') {
      const c = this.c; let all = 1; // all: 1 once every puff stands where it stays
      this.puffs.forEach((f, i) => { const u = clamp(k * 1.5 - f.d * .28, 0, 1), e = 1 - (1 - u) ** 3; v.set(c.x, this.floor + .15, c.z).lerp(f.p, .25 + .75 * e); this.uP[i].set(v.x, v.y, v.z, f.r * e); all = Math.min(all, u); this.inst.setMatrixAt(i, m.compose(v, q, s.setScalar(Math.max(.001, f.r * e * .97)))); });
      if (this.vol && (all < 1 ? k : 1) !== this.stood) { this.stood = all < 1 ? k : 1; this.vol.shape = true; }
      this.inst.instanceMatrix.needsUpdate = true; this.body.material.uniforms.uA.value = a; this.shade.material.uniforms.uA.value = .5 * k * a;
    } else if (this.type === 'molotov') {
      this.pool.material.uniforms.uGrowR.value = Math.max(.01, k); this.pool.material.uniforms.uA.value = a; this.shade.material.uniforms.uA.value = .55 * k * a; this.inst.material.uniforms.uA.value = a;
      if (!this.vol) this.inst.material.uniforms.uK.value = Math.max(.001, k); else if (k !== this.stood) { this.stood = this.vol.own.uK.value = Math.max(.001, k); this.vol.shape = true; }
    } else { const e = k < 1 ? 1 + 2.4 * (k - 1) ** 3 + 1.4 * (k - 1) ** 2 : 1, z = Math.max(.001, e) * (this.type === 'flash' ? .62 : .6); this.body.scale.setScalar(z); this.body.material.uniforms.uA.value = a; this.castM.position.copy(this.body.position); this.castM.rotation.copy(this.body.rotation); this.castM.scale.copy(this.body.scale); }
  }
  dispose() { for (const r of this.res) r.dispose(); }
}

// True-size footprint shown while a throw is highlighted.
export class Footprint {
  constructor(L, env) {
    const c = env.toWorld(...L.land), f = env.floorAt(c.x, c.z, c.y), b = new Vector3(c.x, f != null && Math.abs(f - c.y) < 1.2 ? Math.min(f, c.y + .2) : c.y, c.z);
    this.geo = disc(b, RADIUS[L.type] * S, env.floorAt); this.mesh = decal(env, this.geo, 0, L.type === 'smoke' ? new Color('#ffffff') : COL[L.type], null, 11); this.mesh.material.depthTest = false; this.set(0, 0);
  }
  set(k, a) { this.mesh.material.uniforms.uGrowR.value = Math.max(.001, k); this.mesh.material.uniforms.uA.value = a; this.mesh.visible = a > .01; }
  dispose() { this.geo.dispose(); this.mesh.material.dispose(); }
}

export function pins(list) { // vertical hairlines from the floor to the labels: one merged tube, scaled by uniform height
  const pos = [], off = [], at = [], idx = [], n = 4;
  list.forEach((p, i) => { for (let j = 0; j < 2; j++) for (let k = 0; k < n; k++) { const a = k / n * 6.2832; pos.push(p.x, p.y, p.z); off.push(Math.cos(a), 0, Math.sin(a)); at.push(j, 0); if (!j) { const o = i * n * 2, q = (k + 1) % n; idx.push(o + k, o + k + n, o + q, o + q, o + k + n, o + q + n); } } });
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3)); g.setAttribute('aOff', new BufferAttribute(new Float32Array(off), 3)); g.setAttribute('aT', new BufferAttribute(new Float32Array(at), 2)); g.setIndex(idx); return g;
}
export class Pins {
  constructor(env) {
    this.h = U(1); const vs = X.TUBE_VS.replace('uniform float uR', 'uniform float uH, uR').replace('vT = aT;', 'vT = aT; w.y += aT.x * uH;'), mk = o => { const m = tubeMat({ side: DoubleSide, ...o }, env.u, env); m.vertexShader = vs; m.uniforms.uH = this.h; m.uniforms.uTaper.value = 0; m.uniforms.uR.value = .75; return m; };
    this.a = new Mesh(new BufferGeometry(), mk({})); this.b = new Mesh(this.a.geometry, mk({ depthFunc: GreaterDepth })); this.group = new Group(); this.group.add(this.a, this.b); for (const m of [this.a, this.b]) { m.frustumCulled = false; m.renderOrder = 18; }
  }
  set(list) { this.a.geometry.dispose(); this.a.geometry = this.b.geometry = pins(list); this.n = list.length; }
  sync(h, show) { this.h.value = h; this.group.visible = this.n > 0 && show > .01; this.a.material.uniforms.uA.value = .85 * show; this.b.material.uniforms.uA.value = .35 * show; }
  dispose() { this.a.geometry.dispose(); this.a.material.dispose(); this.b.material.dispose(); }
}
