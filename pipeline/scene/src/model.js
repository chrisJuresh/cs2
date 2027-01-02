// One map: GPU meshes, height maps for floor lookups, and the soft contact shade under the slab.
import { Box3, Sphere, CustomBlending, FloatType, FrontSide, HalfFloatType, InstancedBufferAttribute, InstancedBufferGeometry, LinearFilter, LinearMipmapLinearFilter, Matrix3, Matrix4, Mesh, NearestFilter, NoColorSpace, OneFactor, OneMinusDstColorFactor, OrthographicCamera, RGBAFormat, RedFormat, BufferAttribute, BufferGeometry, SRGBColorSpace, Scene, ShaderMaterial, Texture, Vector2, Vector3, Vector4, WebGLRenderTarget } from 'three';
import * as X from './shaders.js';
import { FALLS_FS, WATER_FS, WATER_FAST_FS, Waves, fallsFast } from './water.js';
import { airborne } from './moving.js';
import { S } from './util.js';
import { PM } from './throws.js';
import { parseGLB, unbase64, unpack } from './glb.js';
import { regather, tiles } from './light.js';

const U = value => ({ value }), HN = 768;
const TAPS = [[0, 0], [.16, 0], [-.16, 0], [0, .16], [0, -.16]];
const NOSKIRT = U(new Vector2(-1, 1));
// Layers: 0 stands still, MOVES moves with time, HIDES is the still model once more as depth alone, which hides what moves behind it
const LIVELY = /^(water|leaves|sway)$/;
export const MOVES = 1, HIDES = 2;
// three.js sorts the parts by how far their middles are, and would go through every corner for that: 0.15 s for a map on a tablet. A few hundred corners say the same.
const middle = g => { const p = g.attributes.position, b = new Box3(), v = new Vector3(); for (let i = 0, n = Math.max(1, p.count / 400 | 0); i < p.count; i += n) b.expandByPoint(v.fromBufferAttribute(p, i)); b.getBoundingSphere(g.boundingSphere = new Sphere()); };
const breathe = () => new Promise(r => setTimeout(r)); // a tablet takes half a second over all of this, and the page can't answer in between unless it is let in
let blank; const none = () => blank || (blank = Object.assign(new Texture(), { name: 'none' }));

// light: what the model lost when it was cut open (see pipeline/maquette/light.py). Without it the model is lit as it stands.
// fold: for tablets and phones, where each triangle lies in the atlas that keeps the light (see pipeline/maquette/unfold.py and light.js).
export async function buildModel(id, b64, env, light, fold) {
  const { meshes, extras, images } = await parseGLB(unbase64(b64));
  const b = extras.bounds, mn = b.min, mx = b.max, floor = extras.floor ?? mn[2];
  // every map is moved so that its slab stands at the origin
  const off = new Vector3(-(mn[0] + mx[0]) / 2 * S, -floor * S, (mn[1] + mx[1]) / 2 * S);
  const half = new Vector3((mx[0] - mn[0]) / 2 * S, (mx[2] - floor) * S, (mx[1] - mn[1]) / 2 * S), rad = Math.hypot(half.x, half.z);
  const M = { id, off, half, rad, floor, extras, levels: {}, stores: [], uSize: U(1), uTall: U(3), disposables: [], toWorld: (x, y, z, v = new Vector3()) => v.set(x * S + off.x, z * S + off.y, -y * S + off.z) };
  const move = new Matrix4().makeTranslation(off.x, off.y, off.z), textures = new Map(), own = x => (M.disposables.push(x), x);
  const tex = t => { if (!t) return null; if (!textures.has(t.image)) { const x = own(new Texture(t.image)); x.colorSpace = SRGBColorSpace; x.flipY = false; x.generateMipmaps = true; x.minFilter = LinearMipmapLinearFilter; x.magFilter = LinearFilter; x.anisotropy = env.aniso; x.needsUpdate = true; textures.set(t.image, x); } return textures.get(t.image); };
  const plan = async url => { const x = own(new Texture(await createImageBitmap(new Blob([unbase64(url.split(',')[1])], { type: 'image/webp' }), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }))); x.colorSpace = NoColorSpace; x.flipY = false; x.generateMipmaps = false; x.minFilter = x.magFilter = LinearFilter; x.needsUpdate = true; images.push(x.image); return x; };
  const sky = {}, bounce = {}, B = light && light.bounce; for (const k in light ? light.sky : {}) sky[k] = await plan(light.sky[k]);
  // light off walls and floors and from lamps, worked out in advance for some maps (see pipeline/maquette/bounce.py)
  for (const k in B ? B.levels : {}) { const l = B.levels[k], [up, side] = await Promise.all([plan(l.up), plan(l.side)]); bounce[k] = { tUp: U(up), tSide: U(side), uRange: U(new Vector4(...B.range)), uFloorAt: U(new Vector2(l.floor[0] * S + off.y, (l.floor[1] - l.floor[0]) * S)) }; }
  const skyAt = light ? new Vector4(light.frame[0] * S + off.x, -(light.frame[1] + light.frame[2]) * S + off.z, light.frame[2] * S, 0) : new Vector4(0, 0, 1, 0);
  for (const [nth, m] of meshes.entries()) {
    if (env.fast) await breathe();
    const name = m.path.includes('lower') ? 'lower' : 'upper', part = m.path.find(p => /^(detail|walls|caps|decks|water|leaves|falls|sway)/.test(p)) || 'detail';
    const kind = part.replace(/_.*/, ''), L = M.levels[name] || (M.levels[name] = { name, meshes: [], pre: [], casts: [], uLift: U(0), uSkirt: U(new Vector2(-1, 1)), foot: 1e9, uAlpha: U(1), tHigh: U(null), tSky: U(sky[name] || env.white), skyAt: U(skyAt), bounce: bounce[name] }), t = tex(m.texture), uv = new Matrix3();
    if (m.texture && m.texture.transform) { const { offset: o = [0, 0], scale: s = [1, 1], rotation: r = 0 } = m.texture.transform; uv.setUvTransform(o[0], o[1], s[0], s[1], -r, 0, 0); }
    const g = m.geometry; own(g); if (!g.attributes.uv) g.setAttribute('uv', g.attributes.position);
    const shared = { uLift: L.uLift, uSkirt: kind === 'walls' ? L.uSkirt : NOSKIRT, uAlpha: L.uAlpha }, side = FrontSide, plain = { ...PM, blending: CustomBlending, side };
    const same = { uTint: env.u[kind] || env.u.caps, uLiftC: env.u.liftC, tHigh: L.tHigh, uSize: M.uSize, uTall: M.uTall, tSky: L.tSky, uSkyAt: L.skyAt, uCapped: U(kind === 'caps' || kind === 'decks' ? 1 : 0), uRim: kind === 'caps' ? env.u.rim : U(0) };
    if (env.fast) middle(g); if (fold && kind !== 'falls') fastPart(m, fold.parts[nth], g, { L, name, kind, t, uv, side, shared, same });
    const mat = fold && kind !== 'falls' ? null : own(new ShaderMaterial({ vertexShader: X.MODEL_VS, fragmentShader: kind === 'water' ? WATER_FS : kind === 'falls' ? FALLS_FS : X.MODEL_FS, defines: { ...env.defines, ...(kind === 'leaves' && { LEAVES: 1 }), ...(kind === 'sway' && { SWAY: 1 }), ...(L.bounce && { BOUNCE: 1 }) }, ...plain, uniforms: { ...env.u.light, ...shared, ...L.bounce, tMap: U(t || none()), uHasMap: U(t ? 1 : 0), uUvM: U(uv), uTint: env.u[kind] || env.u.caps, uFoot: U(0), uPlaster: U(kind === 'detail' || kind === 'leaves' || kind === 'sway' ? 0 : 1), uRim: kind === 'caps' ? env.u.rim : U(0), uSat: U(1), uLiftC: env.u.liftC, tHigh: L.tHigh, uSize: M.uSize, uLow: env.u.low, uTall: M.uTall, uRoom: env.u.room, tSky: L.tSky, uSkyAt: L.skyAt, uCapped: U(kind === 'caps' || kind === 'decks' ? 1 : 0) } }));
    const dep = own(new ShaderMaterial({ vertexShader: X.DEPTH_VS, fragmentShader: X.DEPTH_FS, side: 2, uniforms: shared })), pre = own(new ShaderMaterial({ vertexShader: X.DEPTH_VS, fragmentShader: X.HEIGHT_FS, side, colorWrite: false, blending: CustomBlending, uniforms: shared })); // not the normal blending: levelLook (index.js) changes it, and three.js would make a new shader for that
    if (kind === 'sway' && mat) { g.computeBoundingBox(); mat.uniforms.uFoot.value = g.boundingBox.clone().applyMatrix4(m.matrix).min.y + off.y; }
    if (kind === 'walls') { g.computeBoundingBox(); L.foot = Math.min(L.foot, g.boundingBox.clone().applyMatrix4(m.matrix).min.y + off.y); }
    // where both storeys share an outline, the upper one wins cleanly
    if (name === 'lower') for (const x of [mat, pre]) if (x) { x.polygonOffset = true; x.polygonOffsetFactor = 0; x.polygonOffsetUnits = 4; }
    const mk = (mt, list, order) => { const o = new Mesh(g, mt); o.matrixAutoUpdate = false; o.matrix.copy(m.matrix).premultiply(move); o.matrixWorldNeedsUpdate = true; o.frustumCulled = false; o.renderOrder = order; list.push(o); return o; };
    if (kind === 'falls') { if (env.fast) fallsFast(mat, env); mat.side = 2; mk(mat, L.meshes, name === 'lower' ? 2 : 4).layers.set(MOVES); continue; } // water one sees through casts no shade
    const shown = mat && mk(mat, L.meshes, name === 'lower' ? 2 : 4); if (LIVELY.test(kind)) shown?.layers.set(MOVES); else mk(pre, L.meshes, 0).layers.set(HIDES); mk(pre, L.pre, name === 'lower' ? 1 : 3).visible = false; mk(dep, L.casts, 0).airy = kind === 'leaves' || kind === 'sway';
  }
  // The same part twice over: as it is drawn, with its colour and its place in the atlas, and as its light is stored, tile by tile.
  function fastPart(m, f, g, { L, name, kind, t, uv, side, shared, same }) {
    const A = g.attributes, from = new Uint32Array(unpack(f.from, f.nv, 4, 'INDICES').buffer), at = new Uint16Array(unpack(f.uv, f.nv, 4, 'ATTRIBUTES').buffer), index = new Uint32Array(unpack(f.i, f.ni, 4, 'TRIANGLES').buffer), d = own(new BufferGeometry()), b = own(new BufferGeometry()), water = kind === 'water', lively = { ...(kind === 'leaves' && { LEAVES: 1 }), ...(kind === 'sway' && { SWAY: 1 }) };
    const put = (k, a, T, size) => { const x = new BufferAttribute(regather(a, from, f.nv, T, size), size, a.normalized); d.setAttribute(k, x); b.setAttribute(k, x); return x; }, typeOf = a => (a.data || a).array.constructor;
    put('position', A.position, typeOf(A.position), 4); const aL = new BufferAttribute(at, 2, true); d.setAttribute('aL', aL); b.setAttribute('aL', aL); if (A.color) put('color', A.color, typeOf(A.color), 4); if (t) { put('uv', A.uv, typeOf(A.uv), 2); b.deleteAttribute('uv'); if (!water) d.deleteAttribute('color'); }
    put('normal', A.normal, typeOf(A.normal), 4); d.deleteAttribute('normal'); d.setIndex(new BufferAttribute(index, 1)); const s = tiles(at, index); b.setIndex(new BufferAttribute(s.index, 1)); middle(d); b.boundingSphere = d.boundingSphere; for (const k of ['normal', 'color', 'uv']) g.deleteAttribute(k); // what is left of the first copy only casts shade
    const mat = own(new ShaderMaterial({ vertexShader: X.DRAW_VS, fragmentShader: env.finish(water ? WATER_FAST_FS.replace('#include_light', X.LIGHT_AT) : X.DRAW_FS, false), defines: { ...(water && d.attributes.color && { WATER: 1 }), ...(t ? { MAP: 1 } : !/^(detail|leaves|sway)$/.test(kind) && { TINT: 1 }), ...lively }, ...PM, blending: CustomBlending, side, uniforms: { ...env.u.light, ...env.stored.u, ...shared, ...same, uRoom: env.u.room, uFoot: U(0), tMap: U(t || none()), uUvM: U(uv) } }));
    if (water) { const q = new Box3().setFromBufferAttribute(A.position).applyMatrix4(m.matrix.clone().premultiply(move)); const w = own(new Waves(env, q)); Object.assign(mat.uniforms, w.uniforms); (M.waves ||= []).push(w); }
    if (name === 'lower') { mat.polygonOffset = true; mat.polygonOffsetFactor = 0; mat.polygonOffsetUnits = 4; }
    const o = new Mesh(d, mat), q = new Mesh(b, own(env.stored.material({ ...lively, ...(L.bounce && { BOUNCE: 1 }) }, { ...L.bounce, ...same, uPlaster: U(/^(detail|water|leaves|sway)$/.test(kind) ? 0 : 1), uSat: U(1), uLift: U(0), uSkirt: shared.uSkirt, tMap: U(none()), uHasMap: U(0), uAlpha: U(1) }))); q.userData.at = s.at; M.stores.push(q); L.meshes.push(o);
    for (const x of [o, q]) { x.matrixAutoUpdate = false; x.matrix.copy(m.matrix).premultiply(move); x.matrixWorld.copy(x.matrix); x.matrixWorldNeedsUpdate = true; x.frustumCulled = false; } o.renderOrder = name === 'lower' ? 2 : 4; if (LIVELY.test(kind)) o.layers.set(MOVES);
    if (kind === 'detail') L.live ||= { vertexShader: X.MODEL_VS, fragmentShader: X.MODEL_FS, defines: { ...env.defines, ...(L.bounce && { BOUNCE: 1 }) }, uniforms: { ...env.u.light, ...shared, ...L.bounce, ...same, tMap: U(none()), uHasMap: U(0), uUvM: U(uv), uFoot: U(0), uPlaster: U(0), uSat: U(1), uLow: env.u.low, uRoom: env.u.room } }; // for the players, who are too few to store light for (players.js)
    if (kind === 'sway') { g.computeBoundingBox(); mat.uniforms.uFoot.value = g.boundingBox.clone().applyMatrix4(m.matrix).min.y + off.y; }
  }
  for (const k in (light && light.glow) || {}) {
    const p = light.glow[k], L = M.levels[k]; if (!L) continue;
    const g = own(new BufferGeometry()); g.setAttribute('position', new BufferAttribute(new Uint16Array(unpack(p.v, p.nv, 8, 'ATTRIBUTES').buffer), 4)); g.setAttribute('color', new BufferAttribute(unpack(p.c, p.nv, 4, 'ATTRIBUTES'), 4, true)); g.setIndex(new BufferAttribute(new Uint32Array(unpack(p.i, p.ni, 4, 'TRIANGLES').buffer), 1));
    const mt = own(new ShaderMaterial({ vertexShader: X.GLOW_VS, fragmentShader: env.finish(X.GLOW_FS, false), ...PM, blending: CustomBlending, side: 2, polygonOffset: true, polygonOffsetFactor: 0, polygonOffsetUnits: -2, uniforms: { uLamp: env.u.light.uLamp, uLift: L.uLift, uSkirt: NOSKIRT, uAlpha: L.uAlpha } })), o = new Mesh(g, mt), q = p.q * S;
    o.matrixAutoUpdate = false; o.matrix.set(q, 0, 0, p.min[0] * S + off.x, 0, 0, q, p.min[2] * S + off.y, 0, -q, 0, -p.min[1] * S + off.z, 0, 0, 0, 1); o.matrixWorldNeedsUpdate = true; o.frustumCulled = false; o.renderOrder = k === 'lower' ? 2 : 4; L.meshes.push(o);
    const at = h => [h[0] * S + off.x, h[2] * S + off.y, -h[1] * S + off.z], sprites = (attrs, mt, order) => {
      const g = own(new InstancedBufferGeometry()); g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
      for (const [n, size, v] of attrs) { g.setAttribute(n, new InstancedBufferAttribute(new Float32Array(v), size)); g.instanceCount = v.length / size; }
      const m = new Mesh(g, own(mt)); m.matrixAutoUpdate = false; m.frustumCulled = false; m.renderOrder = order; L.meshes.push(m); return m; };
    const lamp = { uLamp: env.u.light.uLamp, uLift: L.uLift, uSkirt: NOSKIRT, uAlpha: L.uAlpha }, H = p.halo || [];
    if (H.length) sprites([['aL', 4, H.flatMap(h => [...at(h), h[3] * S])], ['aC', 3, H.flatMap(h => h.slice(4, 7))], ...[0, 1, 2].map(i => ['aS' + i, 4, H.flatMap(h => { const q = h.slice(7 + i * 4, 11 + i * 4); return q.length ? [q[0], q[2], -q[1], q[3] * S] : [0, 0, 0, 0]; })])],
      new ShaderMaterial({ vertexShader: X.HALO_VS, fragmentShader: env.finish(X.HALO_FS), defines: env.fast ? { FAST: 1 } : {}, ...PM, blending: CustomBlending, blendSrc: env.fast ? OneMinusDstColorFactor : OneFactor, depthWrite: false, uniforms: { ...lamp, uVP: env.u.vp, uView: env.u.view } }), 9);
    if (p.flames) sprites([['aF', 4, p.flames.flatMap(f => [...at(f), f[3] * S])]], new ShaderMaterial({ vertexShader: X.FLAME_VS, fragmentShader: env.finish(X.FLAME_FS), ...PM, depthWrite: false, uniforms: { ...lamp, uTime: env.u.light.uTime, uView: env.u.view } }), 10).layers.set(MOVES);
  }
  for (const k in (light && light.moves) || {}) {
    const L = M.levels[k]; if (!L) continue;
    const o = airborne(light.moves[k], off, { ...env.u.light, ...L.bounce, uView: env.u.view, uLift: L.uLift, uSkirt: NOSKIRT, uAlpha: L.uAlpha, uRoom: env.u.room, tSky: L.tSky, uSkyAt: L.skyAt }, { ...env.defines, ...(L.bounce && { BOUNCE: 1 }) }, own, env); o.layers.set(MOVES); L.meshes.push(o);
  }
  for (const l of Object.values(M.levels)) l.moves = l.meshes.some(o => o.layers.mask === 1 << MOVES);
  M.all = Object.values(M.levels).flatMap(l => [...l.meshes, ...l.pre]); M.casts = Object.values(M.levels).flatMap(l => l.casts);
  if (env.fast) await breathe();
  // walls, roofs and ceilings that cast shade but are never drawn
  M.real = (light ? light.parts : []).map(p => { const g = own(new BufferGeometry()); g.setAttribute('position', new BufferAttribute(new Uint16Array(unpack(p.v, p.nv, 8, 'ATTRIBUTES').buffer), 4)); g.setIndex(new BufferAttribute(new Uint32Array(unpack(p.i, p.ni, 4, 'TRIANGLES').buffer), 1)); const o = new Mesh(g, env.meshDepth), k = p.q * S; o.matrixAutoUpdate = false; o.matrix.set(k, 0, 0, p.min[0] * S + off.x, 0, 0, k, p.min[2] * S + off.y, 0, -k, 0, -p.min[1] * S + off.z, 0, 0, 0, 1); o.matrixWorldNeedsUpdate = true; o.frustumCulled = false; o.lifted = p.when === 'lifted'; g.computeBoundingBox(); if (env.fast) middle(g); o.box = g.boundingBox.clone().applyMatrix4(o.matrix); return o; });
  M.hasLower = !!M.levels.lower;
  if (M.levels.upper && M.levels.lower && M.levels.upper.foot > .1 && M.levels.upper.foot < 1e8) M.levels.upper.uSkirt.value.set(M.levels.upper.foot + .03, 0);
  if (env.fast) await breathe(); survey(M, env);
  // the image is on the GPU now, so the decoded copies can be kept small: they stay only for context restores
  M.dispose = () => { for (const d of M.disposables) d.dispose(); for (const i of images) i.close && i.close(); M.contact && M.contact.dispose(); M.contact2 && M.contact2.dispose(); for (const l of Object.values(M.levels)) { l.height = null; l.high && l.high.dispose(); } };
  return M;
}

// Looks straight down once to learn the floor height everywhere, the outline, and the contact shade.
export function survey(M, env) {
  const { renderer: R } = env, size = Math.max(M.half.x, M.half.z) * 2 + 9; M.size = size;
  const cam = new OrthographicCamera(-size / 2, size / 2, size / 2, -size / 2, .1, 200); cam.position.set(0, 100, 0); cam.up.set(0, 0, -1); cam.lookAt(0, 0, 0); cam.updateMatrixWorld();
  const rt = new WebGLRenderTarget(HN, HN, { type: FloatType, format: RGBAFormat, RedFormat, minFilter: NearestFilter, magFilter: NearestFilter, generateMipmaps: false, colorSpace: NoColorSpace }), sc = new Scene();
  M.uSize.value = size; const mats = {}, keep = {};
  for (const l of Object.values(M.levels)) { keep[l.name] = l.uLift.value; l.uLift.value = 0; for (const c of l.casts) if (!c.airy) { sc.add(c); mats[l.name] = 1; } } // leaves are not a floor to stand on
  const h = new ShaderMaterial({ vertexShader: X.DEPTH_VS, fragmentShader: X.HEIGHT_FS, side: 2, uniforms: { uLift: U(0), uSkirt: NOSKIRT } });
  const draw = (rt_ = rt) => { const old = R.getRenderTarget(); R.setRenderTarget(rt_); R.setClearColor(0, 0); R.clear(); sc.overrideMaterial = h; R.render(sc, cam); R.setRenderTarget(old); };
  for (const l of Object.values(M.levels)) {
    for (const o of Object.values(M.levels)) for (const c of o.casts) c.visible = o === l;
    l.high && l.high.dispose(); l.high = new WebGLRenderTarget(2048, 2048, { type: HalfFloatType, format: RedFormat, minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false }); draw(l.high); l.high.depthBuffer = false; l.tHigh.value = l.high.texture;
    if (l.height) continue; draw(); const px = new Float32Array(HN * HN * 4); R.readRenderTargetPixels(rt, 0, 0, HN, HN, px); const y = new Float32Array(HN * HN); for (let i = 0; i < y.length; i++) y[i] = px[i * 4 + 1] > .5 ? px[i * 4] : -1; l.height = y;
  }
  M.hasLower = !!(M.levels.lower && M.levels.upper); const contact = () => {
    draw(); const o = { type: HalfFloatType, depthBuffer: false }, A = new WebGLRenderTarget(512, 512, o), B = new WebGLRenderTarget(512, 512, o), st = 2.8 / 9 / size;
    env.pass(X.BLUR_FS, { tSrc: rt.texture, uDir: [st, 0], uFirst: 1 }, A); env.pass(X.BLUR_FS, { tSrc: A.texture, uDir: [0, st], uFirst: 0 }, B); A.dispose(); return B;
  };
  M.contact && M.contact.dispose(); M.contact2 && M.contact2.dispose(); M.contact2 = null;
  for (const c of M.casts) c.visible = true; M.contact = contact(); if (M.hasLower) { for (const c of M.levels.upper.casts) c.visible = false; M.contact2 = contact(); for (const c of M.levels.upper.casts) c.visible = true; }
  rt.dispose(); h.dispose(); for (const c of M.casts) sc.remove(c);
  for (const l of Object.values(M.levels)) l.uLift.value = keep[l.name];
  const at = (H, x, z) => { const i = Math.floor((x / size + .5) * HN), j = Math.floor((-z / size + .5) * HN); return i < 0 || j < 0 || i >= HN || j >= HN ? -1 : H[j * HN + i]; };
  M.heightAt = (name, x, z) => at(M.levels[name].height, x, z);
  // nearest floor to a hinted height, over both storeys
  M.floorAt = (x, z, y) => { let best = null; for (const l of Object.values(M.levels)) { const f = at(l.height, x, z); if (f >= 0 && (best == null || Math.abs(f - y) < Math.abs(best - y))) best = f; } return best; };
  M.levelAt = (x, z, y) => { let b = null, d = 1e9; for (const l of Object.values(M.levels)) { const f = at(l.height, x, z), e = f < 0 ? 1e6 : Math.abs(f - y); if (e < d) { d = e; b = l; } } b = b || Object.values(M.levels)[0]; return { size: M.uSize, tHigh: b.tHigh, tSky: b.tSky, skyAt: b.skyAt, bounce: b.bounce }; };
  // Is a point of the lower storey hidden under the upper one? Five looks at the upper outline, so walls and edges do not decide alone.
  // the highest surface in a view: both storeys, or the lower one alone
  M.topAt = (x, z, lower) => { const a = M.levels.lower ? at(M.levels.lower.height, x, z) : -1; return lower && M.levels.lower ? a : Math.max(a, M.levels.upper ? at(M.levels.upper.height, x, z) : -1); };
  M.coveredAt = (x, y, z) => { if (!M.hasLower) return false; const low = at(M.levels.lower.height, x, z); if (low < 0 || y > low + 1.6) return false; let n = 0; const H = M.levels.upper.height; for (const [a, b] of TAPS) if (at(H, x + a, z + b) - y > .6) n++; return n > 2; };
  if (!M.hull) { // silhouette samples for framing, and which ground is covered
    M.solid = (x, z) => Object.values(M.levels).some(l => at(l.height, x, z) >= 0);
    const dirs = 40, turns = Array.from({ length: dirs }, (_, d) => [Math.cos(d / dirs * 6.28319), Math.sin(d / dirs * 6.28319)]), hull = {}; for (const l of Object.values(M.levels)) {
      const best = Array.from({ length: dirs }, () => [-1e9, 0, 0]); let top = 0;
      for (let j = 0; j < HN; j += 3) { // furthest in some direction is always the first or the last point of a row
        let a = -1, b = -1; for (let i = 0; i < HN; i += 3) { const y = l.height[j * HN + i]; if (y < 0) continue; top = Math.max(top, y); if (a < 0) a = i; b = i; } if (a < 0) continue;
        for (const i of [a, b]) { const y = l.height[j * HN + i], x = ((i + .5) / HN - .5) * size, z = -((j + .5) / HN - .5) * size; for (let d = 0; d < dirs; d++) { const k = x * turns[d][0] + z * turns[d][1]; if (k > best[d][0]) best[d] = [k, x, z, y]; } }
      }
      hull[l.name] = best.flatMap(b => [new Vector3(b[1], 0, b[2]), new Vector3(b[1], b[3], b[2])]); l.top = top;
    }
    M.hull = hull; if (hull.upper && hull.lower) hull.upper = [...hull.upper, ...hull.lower]; // the upper view shows the whole building
    M.uTall.value = Math.min(5, .8 * M.levels[M.levels.upper ? 'upper' : 'lower'].top);
  }
}
