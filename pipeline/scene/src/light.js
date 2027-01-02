// The light of a map, worked out once on the graphics card and kept in a picture (an atlas), for tablets and phones.
// Nothing about the light depends on where you look from, so a moving map only has to look it up: two reads a pixel where studio.js needs about sixty.
// The picture is made by the same shader the computer draws with (MODEL_FS with STORE), so both look alike. Two are kept: the one on show, and the one
// being made or shown before, so that going back to a side you just left is instant and one can fade into the other.
import { Color, CustomBlending, DepthTexture, UnsignedIntType, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, Matrix4, Mesh, NearestFilter, NoBlending, OrthographicCamera, PlaneGeometry, RGBAFormat, Scene, ShaderMaterial, UnsignedByteType, Vector2, Vector3, Vector4, WebGLRenderTarget } from 'three';
import * as X from './shaders.js';
import { RAD } from './util.js';

const U = value => ({ value }), TILES = X.TILES, EDGE = 4, QUICK = 1, FINE = 8, FLOOR = 2048;

export class Light {
  constructor(st) {
    this.st = st; this.R = st.R; this.gl = st.R.getContext(); this.size = Math.min(4096, st.R.capabilities.maxTextureSize); this.slots = []; this.job = null; this.batch = 1; this.calm = this.paged = this.tried = 0;
    // what the map's materials read: two atlases and how far one has faded into the other
    this.u = { tLA: U(null), tLB: U(null), uLK: U(0), uLit: U(0), uSunA: U(new Color()), uSunB: U(new Color()), tGA: U(null), tGB: U(null), uFloorAt2: U(new Vector4(0, 0, 1, 0)), tCast: U(null), uCastM: U(new Matrix4()), uCastP: U(new Vector2(1, 1)), uCast: U(0) };
    // the light being stored: a whole set of its own, since the one on show stays as it is until this is done
    this.b = { uSun: U(new Vector3()), uSunCol: U(new Color()), uSkyCol: U(new Color()), uGround: U(new Color()), uGlow: U(new Color()), uAir: U(new Color()), uAirSun: U(new Color()), uHaze: U(0), uTurn: U(new Vector3(1, 0, 1)), uLamp: U(new Color()), tShadow: st.light.tShadow, uShadowM: U(new Matrix4()), uShadowV: U(new Matrix4()), uShadowP: U(new Vector4()), uFrame: U(1), uRoom: U(new Color()), uLow: U(1), uTile: U(new Vector4()) };
    this.cam = new OrthographicCamera(-1, 1, 1, -1, 0, 1); this.scene = new Scene(); this.scene.matrixWorldAutoUpdate = false;
    this.floorMat = new ShaderMaterial({ vertexShader: X.FULL_VS, fragmentShader: X.FLOOR_STORE_FS, defines: { ...st.defines }, depthTest: false, depthWrite: false, blending: NoBlending, uniforms: { ...this.b, tContact: U(null), uContact: U(new Vector4()), uAt: this.u.uFloorAt2 } });
    this.floor = new Mesh(new PlaneGeometry(2, 2), this.floorMat); this.floor.frustumCulled = false; this.floorScene = new Scene(); this.floorScene.add(this.floor);
    // storing waits while you touch or scroll anything, so it never makes the page stutter
    this.off = new AbortController(); for (const e of ['pointerdown', 'pointermove', 'touchmove', 'wheel', 'scroll', 'keydown']) addEventListener(e, () => { this.calm = performance.now() + 350; if (e === 'scroll') this.paged = this.calm - 150; }, { passive: true, capture: true, signal: this.off.signal });
  }
  // The material that stores one part of a map.
  material(defines, uniforms) { return new ShaderMaterial({ vertexShader: X.STORE_VS, fragmentShader: X.MODEL_FS, defines: { ...this.st.defines, ...defines, STORE: 1 }, side: 2, depthTest: false, depthWrite: false, blending: NoBlending, uniforms: { ...uniforms, ...this.b } }); }
  slot() { const n = this.size, t = { type: UnsignedByteType, format: RGBAFormat, depthBuffer: false, magFilter: LinearFilter }, a = new WebGLRenderTarget(n, n, { ...t, minFilter: LinearMipmapLinearFilter, generateMipmaps: true }), g = new WebGLRenderTarget(FLOOR, FLOOR, { ...t, minFilter: LinearFilter, generateMipmaps: false });
    for (const x of [a, g]) { this.R.initRenderTarget(x); x.scissorTest = true; x.texture.generateMipmaps = false; } return { a, g, key: null, sun: new Color(), fine: false }; }
  free() { for (const s of this.slots) { s.a.dispose(); s.g.dispose(); } this.slots = []; this.tile?.dispose(); this.raw?.dispose(); this.raw = this.tile = this.cast0 = this.shaded = null; this.job = this.after = null; this.fence = null; this.on = null; this.u.uLK.value = 0; }
  get busy() { return !!this.job; }
  has(key) { return this.slots.some(s => s.key === key); }
  /* Asks for the light of a map in a look. want: {key, M, look, lower, inside}. Resolves when it can be shown, false if something else was asked for since. */
  want(o) {
    this.after = null; if (this.job?.key === o.key && this.job.ahead) { const j = this.job; this.settle(); j.ahead = j.shown = false; j.rush = o.rush; this.next = j.slot; return j.ready; }
    if (this.job?.key === o.key && !this.job.shown) return this.job.ready; this.job?.done(false); this.job = null; this.settle();
    const have = this.slots.find(s => s.key === o.key); if (have && have.fine) { this.next = have; if (this.shaded !== have) this.shade({ ...o, slot: have }); return Promise.resolve(true); }
    let slot = have || this.slots.find(s => s !== this.on); if (!slot || slot === this.on && !have) { slot = this.slot(); this.slots.push(slot); }
    const job = { ...o, slot, at: 0, n: have ? FINE : QUICK, shown: !!have, sun: new Vector3() }; job.ready = new Promise(r => { job.done = r; }); this.job = job; this.next = slot; if (have) job.done(true); else { slot.key = null; slot.fine = false; } this.prepare(job); return job.ready;
  }
  // The light of a look that may well be asked for next (the other side), made before the one on show gets its finest version: a quick other side is worth more. It takes the place of the light before, never of the one on show.
  ahead(o) {
    const on = this.on, now = this.job; if (now && (!now.shown || now.ahead || now.slot !== on) || !on || on !== this.next || on.key === o.key || this.u.uLK.value > 0 || this.has(o.key)) return false;
    let slot = this.slots.find(s => s !== on); if (!slot) { slot = this.slot(); this.slots.push(slot); } slot.key = null; slot.fine = false;
    const job = { ...o, slot, at: 0, n: QUICK, shown: true, ahead: true, sun: new Vector3() }; job.ready = new Promise(r => { job.done = r; }); if (now) now.at -= now.at % now.n; this.after = now; this.job = job; this.prepare(job); return true; // a piece that was half done starts again
  }
  // Puts the newest light on show; k 0..1 fades it in over the one before.
  show(k = 1) {
    const n = this.next, u = this.u; if (!n) return; if (!this.on || this.on === n) k = 1;
    if (k >= 1 && this.shaded === n) { const l = this.st.light; for (const m of ['uShadowM', 'uShadowV', 'uShadowP']) l[m].value.copy(this.b[m].value); }
    if (k >= 1) { this.on = n; u.tLA.value = n.a.texture; u.tGA.value = n.g.texture; u.uSunA.value.copy(n.sun); u.uLK.value = 0; } else { u.tLB.value = n.a.texture; u.tGB.value = n.g.texture; u.uSunB.value.copy(n.sun); u.uLK.value = k; }
  }
  settle() { if (this.u.uLK.value > 0) this.show(1); }
  // The sun of a look and its shadow map: also for what is lit as it is drawn, falling water and rain.
  shade(job) {
    const { M, look: { c, n }, lower, inside } = job, b = this.b, st = this.st, az = n.az * RAD, el = n.el * RAD;
    b.uSun.value.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).normalize(); const t = Math.min(1, Math.max(0, .5 + Math.sin(az) * .65)); b.uTurn.value.set(t, 1 - t, 1);
    b.uSunCol.value.copy(c.key); b.uSkyCol.value.copy(c.fill); b.uGround.value.copy(c.ground); b.uGlow.value.copy(c.glow); b.uRoom.value.copy(c.room); b.uLamp.value.setScalar(n.lamp); b.uLow.value = inside ? 1 : n.low;
    st.aim(M, b.uSun.value, b);
    // the shadow map of this view: both storeys on the ground, or the lower one with the real storey over it
    st.casters.clear(); st.reals.clear(); st.casters.add(...M.casts, st.reals); if (M.real.length) st.reals.add(...M.real); const keep = []; for (const l of Object.values(M.levels)) { keep.push([l.uLift, l.uLift.value], [l.uSkirt.value, 'y', l.uSkirt.value.y]); l.uLift.value = 0; if (l.uSkirt.value.x > 0) l.uSkirt.value.y = 0; for (const m of l.casts) { keep.push([m, 'visible', m.visible]); m.visible = !(lower && l === M.levels.upper); } }
    for (const m of M.real) { keep.push([m, 'visible', m.visible]); m.visible = !m.lifted || lower; } st.shadow();
    for (const [o, k, v] of keep) v === undefined ? o.value = k : o[k] = v;
    this.shaded = job.slot;
  }
  prepare(job) {
    const { M, look: { c, n }, lower } = job, el = n.el * RAD; job.slot.sun.copy(c.key); this.shade(job);
    const g = this.floorMat.uniforms; g.tContact.value = (lower && M.contact2 || M.contact).texture; g.uContact.value.set(0, 0, M.size, 0); const H = (M.half.y + 1) / Math.tan(el), s = 2 * (Math.max(M.half.x, M.half.z) + H + 6); this.u.uFloorAt2.value.set(0, 0, s, 0);
    this.scene.clear(); this.scene.add(...M.stores); job.units = TILES * TILES * job.n + 4 * job.n; this.batch = Math.min(this.batch, job.rush ? 24 : 8);
  }
  // The shadow of a landed smoke or burst, drawn again only while it opens. amount: 1, or less while it fades out.
  cast(effect, amount = 1) {
    const g = effect && effect.cast, on = g && g.visible && g.children.length ? amount : 0, u = this.u; u.uCast.value = on; if (!on || g === this.cast0 && effect.k === this.cast1 && this.st.sun.equals(this.cast2)) return; this.cast0 = g; this.cast1 = effect.k; (this.cast2 ||= new Vector3()).copy(this.st.sun);
    if (!this.cm) { this.cm = new WebGLRenderTarget(512, 512, { minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false }); this.cm.depthTexture = new DepthTexture(512, 512, UnsignedIntType); this.cm.depthTexture.minFilter = this.cm.depthTexture.magFilter = NearestFilter; u.tCast.value = this.cm.depthTexture; this.ccam = new OrthographicCamera(-2.6, 2.6, 2.6, -2.6, 0, 40); this.cs = new Scene(); }
    const c = this.ccam, R = this.R; c.position.copy(effect.c).addScaledVector(this.st.sun, 5); c.lookAt(effect.c); c.updateMatrixWorld(true); u.uCastP.value.set(5.2, 40); u.uCastM.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
    const home = g.parent; this.cs.add(g); R.setRenderTarget(this.cm); R.setClearColor(0xffffff, 1); R.clear(); R.render(this.cs, c); home ? home.add(g) : this.cs.remove(g);
  }
  // One small piece of work: one tile of the atlas once over, or a quarter of the floor.
  unit(job) {
    const R = this.R, b = this.b, n = job.n, i = job.at++, tiles = TILES * TILES * n, T = this.size / TILES, W = T + EDGE * 2, k = i % n, seed = (job.shown ? QUICK : 0) + k + 1; b.uFrame.value = seed;
    if (!this.tile || this.tile.width !== W) { this.tile?.dispose(); this.tile = new WebGLRenderTarget(W, W, { type: HalfFloatType, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false, generateMipmaps: false }); }
    R.setClearColor(0, 0);
    if (i < tiles) {
      const t = i / n | 0, x = t % TILES, y = t / TILES | 0; b.uTile.value.set(x * T - EDGE, y * T - EDGE, this.size, W); R.setRenderTarget(this.tile); if (!k) R.clear(); let any = false;
      for (const m of job.M.stores) { const r = m.userData.at; m.geometry.setDrawRange(r[t], r[t + 1] - r[t]); m.visible = r[t + 1] > r[t]; any ||= m.visible; }
      if (any) { for (const m of job.M.stores) blend(m.material, 1 / (k + 1)); R.render(this.scene, this.cam); } else job.at += n - 1 - k;
      if (k === n - 1 || !any) { const a = job.slot.a; a.viewport.set(x * T, y * T, T, T); a.scissor.copy(a.viewport); if (any) this.st.pass(X.KEEP_FS, { tSrc: this.tile.texture, uAt: [x * T - EDGE, y * T - EDGE] }, a); else { R.setRenderTarget(a); R.clear(); } }
    } else { const g = job.slot.g, q = (i - tiles) / n | 0; g.viewport.set(0, 0, FLOOR, FLOOR); g.scissor.set(0, q * FLOOR / 4, FLOOR, FLOOR / 4); b.uFrame.value = seed; blend(this.floorMat, 1 / (k + 1)); if (!this.raw) { this.raw = new WebGLRenderTarget(FLOOR, FLOOR, { type: UnsignedByteType, format: RGBAFormat, depthBuffer: false, minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false }); R.initRenderTarget(this.raw); this.raw.scissorTest = true; }
      this.raw.viewport.copy(g.viewport); this.raw.scissor.copy(g.scissor); R.setRenderTarget(this.raw); R.render(this.floorScene, this.cam);
      if (q === 3 && k === n - 1) { g.scissor.set(0, 0, FLOOR, FLOOR); this.st.pass(X.KEEP_FLOOR_FS, { tSrc: this.raw.texture }, g); } }
  }
  /* Does as much as fits beside everything else in this frame. hurry: someone is waiting for it. Returns whether there is more to do. */
  step(hurry) {
    const job = this.job, gl = this.gl; if (!job) return false; const now = performance.now(); hurry ||= !job.shown;
    if (!hurry && now < this.calm) return true;
    if (this.fence) { // has the graphics card finished the last piece? How long it took decides how large the next may be
      if (gl.getSyncParameter(this.fence, gl.SYNC_STATUS) !== gl.SIGNALED) return true; gl.deleteSync(this.fence); this.fence = null; const ms = now - this.sent; job.spent = (job.spent || 0) + ms;
      if (this.tried++ > 0 && this.tried < 5) { this.first = Math.min(this.first || 1e9, ms); if (this.tried === 4 && this.first > 130 && this.size > 2048) { this.shrink(job); return true; } } // not the very first piece: that one waits for the shader to be made
      // Nobody sees the pieces while a map is set up, or while it stands still and waits for the other side, so they may be large. One per picture leaves the graphics card idle most of the time: 2.4 s on a Mali-G72 where 1.2 will do
      if (job.rush && !job.shown) this.batch = ms < 70 ? Math.min(this.batch * 2, 600) : ms > 140 ? Math.max(1, this.batch * .6) : this.batch; else
      if (job.still && !job.shown) this.batch = ms < 60 ? Math.min(this.batch * 1.5 + 1, 600) : ms > 110 ? Math.max(1, this.batch * .7) : this.batch; else
      this.batch = ms < (hurry ? 38 : 18) ? Math.min(this.batch * 1.5 + .5, 600) : ms > (hurry ? 62 : 26) ? Math.max(1, this.batch * .6) : this.batch;
      if (!hurry && (this.rest = !this.rest)) return true; // every other frame is left to the page
    }
    if (this.tried < 4) this.batch = 1;
    for (let i = Math.max(1, Math.floor(this.batch)); i > 0 && job.at < job.units; i--) this.unit(job);
    this.sent = now; this.fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0); gl.flush();
    if (job.at < job.units) return true; this.blur(job.slot);
    if (!this.seen) { this.seen = true; if (this.black(job.slot)) this.st.unlit?.(); }
    job.slot.key = job.key; if (job.ahead) { const on = this.after; this.job = on; this.after = null; job.done(true); on ? this.prepare(on) : this.shade({ ...job.back, slot: this.on }); return !!on; } // the shadow map is for the light on show again
    if (!job.shown && job.spent > 9000) { job.slot.fine = job.shown = true; this.job = null; job.done(true); return false; } // nothing here is quick enough for the fine version
    if (!job.shown) { job.shown = true; job.rush = false; job.at = 0; job.n = FINE; job.units = (TILES * TILES + 4) * FINE; job.done(true); return true; }
    job.slot.fine = true; this.job = null; return false;
  }
  // A very slow graphics card keeps its light at half the size.
  shrink(job) { const on = this.on; for (const s of this.slots) { s.a.dispose(); s.g.dispose(); } this.slots = []; this.size = 2048; if (on) this.on = null; const slot = this.slot(); this.slots.push(slot); slot.sun.copy(job.slot.sun); job.slot = this.next = slot; job.at = 0; }
  // one step of half size, for parts that are far away; any smaller and the pieces of the atlas would run into each other
  blur(s) { const gl = this.gl, t = this.R.properties.get(s.a.texture).__webglTexture; this.R.state.bindTexture(gl.TEXTURE_2D, t); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, 1); gl.generateMipmap(gl.TEXTURE_2D); this.R.state.unbindTexture(); }
  // Did the graphics card store any light at all? One bug in a driver is enough to get a black map. Looks at 32 by 32 spots, once a visit.
  black(s) {
    const n = 32, t = new WebGLRenderTarget(n, n, { type: UnsignedByteType, format: RGBAFormat, depthBuffer: false, minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false }), b = new Uint8Array(n * n * 4);
    this.st.pass(X.COPY_FS, { tSrc: s.a.texture, uW: 1 }, t); this.R.readRenderTargetPixels(t, 0, 0, n, n, b); t.dispose(); let lit = 0; for (let i = 0; i < b.length; i += 4) if (Math.max(b[i], b[i + 1], b[i + 2]) > 8) lit++; return lit < n * n / 50;
  }
  dispose() { this.off.abort(); this.free(); this.cm?.depthTexture.dispose(); this.cm?.dispose(); this.floorMat.dispose(); this.floor.geometry.dispose(); }
}
function blend(m, k) { if (k >= 1) m.blending = NoBlending; else { m.blending = CustomBlending; m.blendEquation = 100; m.blendSrc = m.blendSrcAlpha = 213; m.blendDst = m.blendDstAlpha = 214; m.blendAlpha = k; } } // constant alpha, one minus constant alpha

/* ---- the map's own parts ---- */
const gather = (a, from, n, T, size) => { const src = a.isInterleavedBufferAttribute ? a.data.array : a.array, step = a.isInterleavedBufferAttribute ? a.data.stride : a.itemSize, at = a.isInterleavedBufferAttribute ? a.offset : 0, m = a.itemSize, out = new T(n * size); for (let i = 0; i < n; i++) { const s = from[i] * step + at, d = i * size; for (let k = 0; k < m && k < size; k++) out[d + k] = src[s + k]; } return out; };
export const regather = gather;
// The triangles of each tile of the atlas, one tile after another. Those on an edge are in both.
export function tiles(uv, index) {
  const n = index.length / 3, N = TILES * TILES, count = new Uint32Array(N + 1), box = new Uint8Array(n * 4), E = (EDGE + 1) * 16, D = 65536 / TILES, cell = v => Math.max(0, Math.min(TILES - 1, v / D | 0));
  for (let t = 0; t < n; t++) { const a = index[t * 3] * 2, b = index[t * 3 + 1] * 2, c = index[t * 3 + 2] * 2; const o = t * 4; box[o] = cell(Math.min(uv[a], uv[b], uv[c]) - E); box[o + 1] = cell(Math.max(uv[a], uv[b], uv[c]) + E); box[o + 2] = cell(Math.min(uv[a + 1], uv[b + 1], uv[c + 1]) - E); box[o + 3] = cell(Math.max(uv[a + 1], uv[b + 1], uv[c + 1]) + E); for (let y = box[o + 2]; y <= box[o + 3]; y++) for (let x = box[o]; x <= box[o + 1]; x++) count[y * TILES + x + 1]++; }
  for (let i = 0; i < N; i++) count[i + 1] += count[i]; const at = count.slice(), out = new Uint32Array(count[N] * 3);
  for (let t = 0; t < n; t++) { const o = t * 4; for (let y = box[o + 2]; y <= box[o + 3]; y++) for (let x = box[o]; x <= box[o + 1]; x++) { const d = at[y * TILES + x]++ * 3; out[d] = index[t * 3]; out[d + 1] = index[t * 3 + 1]; out[d + 2] = index[t * 3 + 2]; } }
  return { index: out, at: Array.from(count, v => v * 3) };
}
