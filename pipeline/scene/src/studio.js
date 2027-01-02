// The studio: key light with its shadow map, the ground with the printed name, and the frame pipeline.
// fast: for tablets and phones. The light is looked up (light.js) and everything is drawn straight to the page, without the large in-between pictures.
import { Color, DataTexture, DepthTexture, Group, HalfFloatType, LinearFilter, Matrix4, Mesh, NearestFilter, NoBlending, OrthographicCamera, PlaneGeometry, RedFormat, Scene, ShaderMaterial, UnsignedByteType, UnsignedIntType, Vector2, Vector3, Vector4, WebGLRenderTarget, WebGLRenderer, CustomBlending, AddEquation, ConstantAlphaFactor, OneMinusConstantAlphaFactor, FramebufferTexture, RGBFormat } from 'three';
import * as X from './shaders.js';
import { PM } from './throws.js';
import { Light } from './light.js';
import { RAD, lerp } from './util.js';

const U = value => ({ value });
export const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
export const FRAMES = 20;
export const DARK = { ground: '#101112', line: '#f1efeb', shadow: '#000000', shadowOpacity: .6, exposure: 1, key: '#fff0dc', fill: '#b9bfc9' };

// The light part of the way from one look to another. From one side of the map to the other the sun crosses the sky, no brighter on the floor at its highest than at either end.
export function between(a, b, k) {
  const o = { dark: (k < .5 ? a : b).dark, c: {}, n: {} }, noon = Math.min(Math.min(1, Math.abs(b.n.az - a.n.az) / 180) * 30, Math.max(0, 88 - Math.max(a.n.el, b.n.el)));
  for (const i in b.c) o.c[i] = a.c[i].clone().lerp(b.c[i], k); for (const i in b.n) o.n[i] = lerp(a.n[i], b.n[i], k); const low = o.n.el; o.n.el += Math.sin(Math.PI * k) * noon; o.c.key.multiplyScalar(Math.sin(low * RAD) / Math.sin(o.n.el * RAD)); return o;
}

export class Studio {
  constructor(canvas, fast = false) {
    this.fast = fast; this.frames = fast ? 8 : FRAMES; // an opaque page layer costs the tablet less than one it has to blend
    const R = this.R = fast ? new WebGLRenderer({ canvas, context: canvas.getContext('webgl2', { alpha: false, antialias: true, depth: true, stencil: false, powerPreference: 'high-performance' }) }) : new WebGLRenderer({ canvas, alpha: true, antialias: false, depth: false, stencil: false, premultipliedAlpha: true, powerPreference: 'high-performance' });
    R.autoClear = false; R.setPixelRatio(1); R.info.autoReset = true;
    const coarse = matchMedia('(pointer: coarse)').matches; this.shadowN = coarse ? 2048 : 4096;
    this.sun = new Vector3();
    this.light = { uSun: U(this.sun), uSunCol: U(new Color(1.02, .955, .85)), uSkyCol: U(new Color(.36, .375, .41)), uGround: U(new Color('#e7ad62')), uGlow: U(new Color(0)), uAir: U(new Color(0)), uAirSun: U(new Color(0)), uHaze: U(0), uTime: U(0), uTurn: U(new Vector3(1, 0, 1)), uLamp: U(new Color(0)), tShadow: U(null), uShadowM: U(new Matrix4()), uShadowV: U(new Matrix4()), uShadowP: U(new Vector4(60, 80, .2, 1 / this.shadowN)), uFrame: U(0) };
    this.u = { light: this.light, px: U(.001), view: U(new Vector2(1, 1)), vp: U(new Matrix4()), caps: U(new Color()), walls: U(new Color()), decks: U(new Color()), rim: U(.12), liftC: U(new Vector2(.9, 1.17)), top: U(new Color()), disc: U(0), line: U(new Color()), casing: U(new Color()), low: U(.4), room: U(new Color()) }; this.white = new DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); this.white.needsUpdate = true;
    this.keyCol = new Color(); this.fillCol = new Color(); this.theme = {}; this.wall0 = new Color(); this.climb = 1; this.az = -126; this.el = 41; this.setSun(1);
    this.defines = { BLOCK: 12, FILTER: 18 };
    this.scene = new Scene(); this.casters = new Scene(); this.reals = new Group(); this.casters.add(this.reals); this.scene.matrixWorldAutoUpdate = true;
    this.makeShadow();
    this.lcam = new OrthographicCamera(-1, 1, 1, -1, 0, 1); this.lcam.matrixAutoUpdate = false; this.lit = 0;
    this.instDepth = new ShaderMaterial({ vertexShader: X.INST_DEPTH_VS, fragmentShader: 'void main(){ gl_FragColor = vec4(1.); }', side: 2 });
    this.meshDepth = new ShaderMaterial({ vertexShader: 'void main(){ gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(position, 1.); }', fragmentShader: 'void main(){ gl_FragColor = vec4(1.); }', side: 2 });
    this.quad = new Mesh(new PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.qs = new Scene(); this.qs.add(this.quad); this.qcam = new OrthographicCamera(-1, 1, 1, -1, 0, 1); this.mats = new Map();
    this.groundMat = new ShaderMaterial({ vertexShader: X.GROUND_VS, fragmentShader: X.GROUND_FS, defines: { ...this.defines }, ...PM, depthWrite: false, uniforms: { ...this.light, tContact: U(null), tContact2: U(null), uLower: U(0), uContact: U(new Vector4(0, 0, 1, 1)), uShadowCol: U(new Color(0)), uPoolCol: U(new Color(1, 1, 1)), uFarCol: U(new Color(1, 1, 1)), uFloor: U(new Vector4(.5, .15, 40, 0)) } });
    this.ground = new Mesh(new PlaneGeometry(400, 400), this.groundMat); this.ground.rotation.x = -Math.PI / 2; this.ground.renderOrder = 0; this.ground.frustumCulled = false; this.scene.add(this.ground);
    this.n = this.m = 0; this.split = false; this.scale = 1; this.slow = 0; this.shadowDirty = true; this.w = this.h = 0; this.renderer = R; this.stored = fast ? new Light(this) : null; if (fast) this.groundFast(); this.aniso = Math.min(fast ? 4 : 8, R.capabilities.getMaxAnisotropy()); this.retheme({})(1);
  }
  makeShadow() {
    if (this.sh) { this.sh.depthTexture.dispose(); this.sh.dispose(); } const n = this.shadowN;
    // two maps side by side: the model as it stands, for cut tops and the studio floor, and the real map, for everything inside
    this.sh = new WebGLRenderTarget(n * 2, n, { format: RedFormat, type: UnsignedByteType, minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false });
    this.sh.depthTexture = new DepthTexture(n * 2, n, UnsignedIntType); this.sh.depthTexture.minFilter = this.sh.depthTexture.magFilter = NearestFilter; this.sh.scissorTest = true; this.light.tShadow.value = this.sh.depthTexture; this.shadowDirty = true;
  }
  size(W, H) {
    const cap = 5.2e6; let d = Math.min(window.devicePixelRatio || 1, 2); d = Math.min(d, Math.sqrt(cap / (W * H))); const w = Math.max(2, Math.round(W * d)), h = Math.max(2, Math.round(H * d));
    this.dpr = d; if (w === this.w && h === this.h) return false; this.w = w; this.h = h; this.R.setSize(w, h, false); if (this.panes) return true;
    if (this.fast) { this.acc && this.acc.dispose(); this.grab && this.grab.dispose(); this.acc = this.grab = null; this.zoomed = 1; this.ease(); return true; }
    this.rt && this.rt.dispose(); this.acc && this.acc.dispose(); this.top && this.top.dispose(); this.top = null;
    const o = { type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false };
    this.rt = new WebGLRenderTarget(w, h, { ...o, samples: w * h > 3.4e6 ? 2 : 4 }); this.acc = new WebGLRenderTarget(w, h, { ...o, depthBuffer: false }); return true;
  }
  // Everything a theme decides, as colours in linear light and plain numbers, so two themes can be mixed.
  resolve(d) {
    const C = x => new Color(x), ground = C(d.ground), dark = ground.r * .2126 + ground.g * .7152 + ground.b * .0722 < .2, air = C(d.air ?? ground.clone().lerp(C(dark ? '#5b6068' : '#ffffff'), dark ? .35 : .6));
    return { dark, c: { ground, line: C(d.line), shadow: C(d.shadow), pool: C(d.key), far: C(d.far ?? d.key), key: C(d.key).multiplyScalar(1.3 * d.exposure * (d.power ?? 1)), fill: C(d.fill).multiplyScalar(.62 * d.exposure), room: C(d.room ?? d.fill).multiplyScalar(.62 * d.exposure), glow: C(d.glow ?? 0).multiplyScalar(.5 * d.exposure),
        caps: C(d.rim ?? (dark ? '#bdb7ad' : '#dedbd5')), walls: C(d.wall ?? (dark ? '#4a4c4f' : '#b4b5b4')), decks: C(d.deck ?? (dark ? '#292c30' : '#c4c5c4')), top: C(d.top ?? ground), air, airSun: C(d.airSun ?? air) },
      n: { shade: d.shadowOpacity, pool: d.pool ?? (dark ? .135 : .4), low: dark ? .12 : .6, lamp: (d.lamp ?? .75) * d.exposure, az: d.sun?.[0] ?? -126, el: d.sun?.[1] ?? 41, disc: d.airSun ? 1 : 0 } };
  }
  // Returns a function of 0..1 that moves the light from what it is now to the new theme.
  retheme(t) {
    const d = this.theme = { ...DARK, ...this.theme, ...t }, b = this.resolve(d), a = this.look || b;
    return k => { const o = between(a, b, k); this.look = k < 1 ? { dark: o.dark, c: Object.fromEntries(Object.entries(o.c).map(([i, v]) => [i, v.clone()])), n: { ...o.n } } : b; this.apply(o); };
  }
  apply({ dark, c, n }) {
    const L = this.light, u = this.u, f = this.groundMat.uniforms; this.dark = dark; this.low0 = u.low.value = n.low;
    L.uGround.value.copy(c.ground); this.glow = c.glow; L.uAir.value.copy(c.air); L.uAirSun.value.copy(c.airSun); u.line.value.copy(c.line); u.casing.value.copy(c.ground); u.top.value.copy(c.top); u.disc.value = n.disc;
    f.uShadowCol.value.copy(c.shadow); f.uFloor.value.x = n.shade; f.uFloor.value.y = n.pool; f.uPoolCol.value.copy(c.pool); f.uFarCol.value.copy(c.far);
    this.keyCol.copy(c.key); this.fillCol.copy(c.fill); this.room = c.room; this.lamp = n.lamp; u.caps.value.copy(c.caps); u.walls.value.copy(c.walls); this.wall0.copy(c.walls); u.decks.value.copy(c.decks); this.setLight(this.lit || 0);
    if (n.az !== this.az || n.el !== this.el) { this.az = n.az; this.el = n.el; this.setSun(this.climb); }
  }
  // In first person the walls lose their dark graphite, so rooms read as rooms.
  inside(k) { this.u.low.value = this.low0 + (1 - this.low0) * k; this.u.walls.value.copy(this.wall0).lerp(this.u.caps.value, k * .75); this.light.uHaze.value = k * this.u.disc.value; }
  // k: 0..1, the light coming up. The key starts low and raking, then climbs to its place.
  setLight(k) { this.lit = k; this.light.uSunCol.value.copy(this.keyCol).multiplyScalar(k * k); this.light.uSkyCol.value.copy(this.fillCol).multiplyScalar(k); this.light.uGlow.value.copy(this.glow).multiplyScalar(k); this.u.room.value.copy(this.room).multiplyScalar(k); this.light.uLamp.value.setScalar((this.lamp ?? 0) * k); this.groundMat.uniforms.uFloor.value.w = k; if (this.fast) this.stored.u.uLit.value = k; }
  setSun(k) { this.climb = k; const az = (this.az - 14 * (1 - k)) * RAD, el = this.el * (.4 + .6 * k) * RAD; this.sun.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).normalize(); const t = Math.min(1, Math.max(0, .5 + Math.sin(az) * .65)); this.light.uTurn.value.x = t; this.light.uTurn.value.y = 1 - t; if (this.aimed) this.aim(this.aimed); }
  // L: whose light it is, the one on show or one that is being stored
  aim(M, s = this.sun, L = this.light) { this.aimed = M; if (this.fast && L === this.light) return; // fit the shadow camera to a model, with headroom for smoke
    const v = this.lcam, r = new Vector3(0, 1, 0).cross(s).normalize(), u = s.clone().cross(r), m = new Matrix4().makeBasis(r, u, s), H = Math.max(M.half.y, M.top || 0) + 2.2; let w = 0, h = 0, z = 0;
    for (const x of [-1, 1]) for (const y of [0, 1]) for (const k of [-1, 1]) { const p = new Vector3(x * (M.half.x + 1), y * H, k * (M.half.z + 1)); w = Math.max(w, Math.abs(p.dot(r))); h = Math.max(h, Math.abs(p.dot(u))); z = Math.max(z, Math.abs(p.dot(s))); }
    const e = Math.max(w, h) + .5; z += 14; let near = z; for (const o of M.real || []) for (const x of ['min', 'max']) for (const y of ['min', 'max']) for (const q of ['min', 'max']) near = Math.max(near, o.box[x].x * s.x + o.box[y].y * s.y + o.box[q].z * s.z + 1);
    Object.assign(v, { left: -e, right: e, top: e, bottom: -e, near: 0, far: near + z }); v.matrix.copy(m).setPosition(s.clone().multiplyScalar(near)); v.matrixWorldNeedsUpdate = true; v.updateMatrixWorld(true); v.updateProjectionMatrix();
    L.uShadowP.value.set(e * 2, near + z, .19, 1 / this.shadowN); L.uShadowV.value.copy(v.matrixWorldInverse); L.uShadowM.value.multiplyMatrices(v.projectionMatrix, v.matrixWorldInverse); this.shadowDirty = true;
  }
  // the passes of the fast path before they are needed, for the page and for a picture
  quads() { const q = (fs, vals) => { const m = new Mesh(this.quad.geometry, this.mat(fs, vals)); return m; }, copy = q(X.COPY_FS, { tSrc: null, uW: 1 }); return { page: [copy], picture: [copy, q(X.KEEP_FS, { tSrc: null, uAt: [0, 0] }), q(X.KEEP_FLOOR_FS, { tSrc: null })] }; }
  mat(fs, vals) {
    let m = this.mats.get(fs); if (!m) { const u = {}; for (const k in vals) u[k] = U(Array.isArray(vals[k]) ? new Vector2() : vals[k]); m = new ShaderMaterial({ vertexShader: X.FULL_VS, fragmentShader: fs, uniforms: u, depthTest: false, depthWrite: false, blending: NoBlending }); this.mats.set(fs, m); } return m;
  }
  pass(fs, vals, target, blend) {
    const m = this.mat(fs, vals);
    for (const k in vals) Array.isArray(vals[k]) ? m.uniforms[k].value.set(...vals[k]) : m.uniforms[k].value = vals[k];
    if (blend != null) { m.blending = CustomBlending; m.blendEquation = AddEquation; m.blendSrc = m.blendSrcAlpha = ConstantAlphaFactor; m.blendDst = m.blendDstAlpha = OneMinusConstantAlphaFactor; m.blendAlpha = blend; } else m.blending = NoBlending;
    this.quad.material = m; this.R.setRenderTarget(target); this.R.render(this.qs, this.qcam);
  }
  shadow() { const R = this.R, n = this.shadowN; R.setClearColor(0xffffff, 1); for (const real of [0, 1]) { this.reals.visible = !!real; this.sh.viewport.set(real * n, 0, n, n); this.sh.scissor.copy(this.sh.viewport); R.setRenderTarget(this.sh); R.clear(); R.render(this.casters, this.lcam); } this.shadowDirty = false; }
  // what: layers to draw. 1 what stands still, 2 what moves, 4 depth of what stands still
  draw(target, cam, what = 3) { const R = this.R; cam.layers.mask = what; this.u.vp.value.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); R.setRenderTarget(target); R.setClearColor(0, 0); R.clear(); R.render(this.scene, cam); }
  groundFast() { const g = this.groundMat, u = this.stored.u, old = g.uniforms; g.dispose(); this.groundMat = this.ground.material = new ShaderMaterial({ vertexShader: X.GROUND_VS, fragmentShader: X.finish(X.FLOOR_FS, false), ...PM, depthWrite: false, uniforms: { ...old, tGA: u.tGA, tGB: u.tGB, uLK: u.uLK, uFloorAt2: u.uFloorAt2 } }); }
  // One frame, straight to the page. At rest eight of them, each a fraction of a pixel aside, are averaged, so edges end up as smooth as on a computer.
  frameFast(rig, still) {
    if (!still) this.stir = performance.now(); else if (this.zoomed < 1 && performance.now() - this.stir < 140) return; // a finger that only pauses: the full size can wait
    // only for a view that moves: giving the canvas another size takes a moment too, which a fading light or a new name isn't worth
    const c = rig.cur, l = rig.look, at = [c.az, c.el, c.h, c.t.x, c.t.y, c.t.z, rig.fp, l?.yaw, l?.pitch, l?.fov]; this.stirs = !still && !!this.at && at.some((v, j) => v !== this.at[j]); this.at = at;
    const R = this.R, k = still ? 1 : this.stirs ? this.scale : this.zoomed || 1, w = Math.round(this.w * k), h = Math.round(this.h * k), i = still ? ++this.n : this.n = 0;
    if (still && i > this.frames) { this.n = this.frames; if (this.split) { rig.jx = rig.jy = 0; rig.update(); this.pass(X.COPY_FS, { tSrc: this.acc.texture, uW: 1 }, null); this.movingFast(rig); } return; }
    rig.jx = i > 1 ? (halton(i, 2) - .5) / this.dpr : 0; rig.jy = i > 1 ? (halton(i, 3) - .5) / this.dpr : 0; rig.update(); this.u.px.value = rig.px; this.u.view.value.set(w, h); this.light.uFrame.value = i % 64;
    // A slow tablet gets a smaller canvas while things move, and the page stretches it. Only a smaller canvas helps: what it costs to smooth its edges and bring it to the screen depends on its size, not on how much of it is drawn.
    if (this.zoomed !== k) { this.zoomed = k; R.setSize(w, h, false); }
    R.setRenderTarget(null); R.setViewport(0, 0, w, h);
    this.u.vp.value.multiplyMatrices(rig.cam.projectionMatrix, rig.cam.matrixWorldInverse); R.setClearColor(this.light.uGround.value, 1); R.clear(); rig.cam.layers.mask = still && this.split ? 1 : 3; R.render(this.scene, rig.cam);
    if (!still) return;
    if (!this.acc) { this.acc = new WebGLRenderTarget(this.w, this.h, { type: HalfFloatType, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false, generateMipmaps: false }); this.grab = new FramebufferTexture(this.w, this.h); this.grab.format = RGBFormat; this.grab.internalFormat = 'RGB8'; this.grab.minFilter = this.grab.magFilter = NearestFilter; }
    R.copyFramebufferToTexture(this.grab); this.pass(X.COPY_FS, { tSrc: this.grab, uW: 1 }, this.acc, 1 / i); if (i > 1) this.pass(X.COPY_FS, { tSrc: this.acc.texture, uW: 1 }, null);
    if (this.split) { rig.jx = rig.jy = 0; rig.update(); this.movingFast(rig); }
  }
  // What moves, over the finished picture of what does not: the still map counts only as depth here.
  movingFast(rig) { const R = this.R; this.u.vp.value.multiplyMatrices(rig.cam.projectionMatrix, rig.cam.matrixWorldInverse); R.setRenderTarget(null); R.setViewport(0, 0, this.w, this.h); R.clearDepth(); rig.cam.layers.mask = 6; R.render(this.scene, rig.cam); }
  // still: refine the picture a little more each frame (edges, soft shadows); otherwise draw a single frame.
  frame(rig, still) {
    if (this.panes) return this.panes.frame(rig, still); if (this.fast) return this.frameFast(rig, still);
    if (this.shadowDirty) this.shadow();
    if (still && this.n >= FRAMES) return this.split && this.moving(rig);
    if (still) { this.n++; const i = this.n; this.light.uFrame.value = i % 64; rig.jx = (halton(i, 2) - .5) / this.dpr; rig.jy = (halton(i, 3) - .5) / this.dpr; } else { this.n = 0; this.light.uFrame.value = 0; rig.jx = rig.jy = 0; }
    rig.update(); this.u.px.value = rig.px; const k = still ? 1 : this.scale, w = Math.round(this.w * k), h = Math.round(this.h * k); this.u.view.value.set(w, h); this.rt.viewport.set(0, 0, w, h); this.rt.scissor.set(0, 0, w, h);
    this.draw(this.rt, rig.cam, still && this.split ? 1 : 3); let src = this.rt;
    if (still) { this.pass(X.COPY_FS, { tSrc: this.rt.texture, uW: 1 }, this.acc, 1 / this.n); src = this.acc; if (this.split) return this.moving(rig); }
    this.out(src.texture, null, k);
  }
  // At rest only what moves is drawn again and laid over the finished picture. A few frames flow into each other, which smooths its edges and shadows.
  moving(rig) {
    if (this.n === 1) this.m = 0; const i = this.m++ % 16 + 1; this.light.uFrame.value = i; rig.jx = (halton(i, 2) - .5) / this.dpr; rig.jy = (halton(i, 3) - .5) / this.dpr; rig.update();
    if (!this.top) { this.top = this.acc.clone(); this.m = 1; } this.draw(this.rt, rig.cam, 6); this.pass(X.COPY_FS, { tSrc: this.rt.texture, uW: 1 }, this.top, this.m === 1 ? 1 : .34); this.out(this.acc.texture, null, 1, this.top.texture);
  }
  out(tex, target, k = 1, top = null) { this.pass(X.OUT_FS, { tSrc: tex, tTop: top || this.white, uTop: top ? 1 : 0, uSeed: 0, uK: k }, target); }
  // Slow machines draw at a lower resolution while things move; the resting picture is always full quality.
  pace(dt) {
    if (this.panes) return; if (this.fast) return this.paceFast(dt);
    if (dt > 27) this.slow++; else this.slow = Math.max(0, this.slow - 1); if (this.slow > 10 && this.scale > .5) { this.scale = Math.max(.5, this.scale - .17); this.slow = 0; if (this.scale <= .5) try { localStorage.setItem('slow', Date.now()); } catch {} } // next time this computer looks the light up too (index.js)
  }
  // Here other work can hold frames up for a moment (a map that loads, light being stored), so that doesn't count, and a sharper picture gets another chance, twice at most.
  paceFast(dt) {
    if (!this.stirs || this.stored.busy && performance.now() > this.stored.calm || dt > 120) { this.seen = 0; return; }
    if (!this.seen) this.mean = 17; this.seen = (this.seen || 0) + 1; this.mean += (Math.min(dt, 45) - this.mean) * .07;
    if (this.seen > 18 && this.mean > 22.5 && this.scale > this.least) { this.scale = Math.max(this.least, this.scale - .17); this.seen = 0; this.keep(); }
    else if (this.seen > 150 && this.mean < 18 && this.scale < 1 && (this.raised || 0) < 2) { this.scale = Math.min(1, this.scale + .17); this.raised = (this.raised || 0) + 1; this.seen = 0; this.keep(); }
  }
  // what this screen could keep up with is remembered for next time, for each size of the map: upright it may manage what it can't on its side
  // least: a canvas of less than about 1100 x 750 isn't what makes a tablet slow (measured upright), so it is never made smaller than that
  ease() { const q = Math.sqrt(8e5 / (this.w * this.h)); this.least = q > .9 ? 1 : Math.max(.5, q); try { this.scale = Math.min(1, Math.max(this.least, JSON.parse(localStorage.getItem('moving-scale') || '{}')[this.w + 'x' + this.h] || 1)); } catch { this.scale = 1; } this.seen = 0; this.raised = 0; }
  keep() { try { const o = JSON.parse(localStorage.getItem('moving-scale') || '{}'), n = { ...o, [this.w + 'x' + this.h]: +this.scale.toFixed(2) }; localStorage.setItem('moving-scale', JSON.stringify(Object.fromEntries(Object.entries(n).slice(-8)))); } catch {} }
  dispose() { this.panes?.dispose(); this.stored?.dispose(); this.grab?.dispose(); for (const m of this.mats.values()) m.dispose(); this.sh.depthTexture.dispose(); this.sh.dispose(); this.white.dispose(); this.rt && this.rt.dispose(); this.acc && this.acc.dispose(); this.top && this.top.dispose(); this.groundMat.dispose(); this.ground.geometry.dispose(); this.quad.geometry.dispose(); this.instDepth.dispose(); this.meshDepth.dispose(); this.R.dispose(); }
}
