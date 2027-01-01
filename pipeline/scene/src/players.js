// The players on the spawn points: one posed CT and one T (pipeline/players), copied to every spawn of a map and lit like the rest of it.
import { BufferAttribute, BufferGeometry, FrontSide, CustomBlending, LinearFilter, LinearMipmapLinearFilter, Matrix3, Mesh, SRGBColorSpace, ShaderMaterial, Texture, Vector2, Vector3 } from 'three';
import * as X from './shaders.js';
import { MeshoptDecoder } from 'meshoptimizer/decoder';
import { PM } from './throws.js';
import { RAD, S } from './util.js';
import { unbase64, unpack } from './glb.js';

const U = value => ({ value });
let kit; // both players, unpacked once for all maps
function unfold(data) {
  return kit || (kit = MeshoptDecoder.ready.then(async () => { const o = {}; for (const [who, m] of Object.entries(data.who)) {
    const a = (k, n, st, mode) => unpack(m[k], n, st, mode).buffer;
    o[who] = { ...m, p: new Int16Array(a('p', m.nv, 8, 'ATTRIBUTES')), n: new Int8Array(a('n', m.nv, 4, 'ATTRIBUTES')), u: new Uint16Array(a('u', m.nv, 4, 'ATTRIBUTES')), i: new Uint32Array(a('i', m.ni, 4, 'TRIANGLES')), tex: await createImageBitmap(new Blob([unbase64(m.tex.split(',')[1])], { type: 'image/webp' }), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }) };
  } return o; }));
}
// Everyone of one side on one storey, as a single mesh.
function crowd(m, q, at, M) {
  const n = at.length, pos = new Float32Array(m.nv * 3 * n), nor = new Int8Array(m.nv * 4 * n), uv = new Uint16Array(m.nv * 2 * n), idx = new Uint32Array(m.ni * n), v = new Vector3(), k = q * S;
  at.forEach(([x, y, z, yaw], j) => {
    M.toWorld(x, y, z, v); const f = M.floorAt(v.x, v.z, v.y); if (f != null && f - v.y < .06 && v.y - f < .2) v.y = f; // the floor of the model, which is a little simpler than the real one. Higher up is water, and they stand in it
    const c = Math.cos(yaw * RAD), s = Math.sin(yaw * RAD), o = j * m.nv;
    for (let i = 0; i < m.nv; i++) { const a = m.p[i * 4], b = m.p[i * 4 + 1], A = m.n[i * 4], B = m.n[i * 4 + 1], t = (o + i) * 3, r = (o + i) * 4; // stored as forward, left, up
      pos[t] = v.x + (a * c - b * s) * k; pos[t + 1] = v.y + m.p[i * 4 + 2] * k; pos[t + 2] = v.z - (a * s + b * c) * k; nor[r] = A * c - B * s; nor[r + 1] = m.n[i * 4 + 2]; nor[r + 2] = -(A * s + B * c); }
    uv.set(m.u, o * 2); for (let i = 0; i < m.ni; i++) idx[j * m.ni + i] = m.i[i] + o;
  });
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(pos, 3)); g.setAttribute('normal', new BufferAttribute(nor, 4, true)); g.setAttribute('uv', new BufferAttribute(uv, 2, true)); g.setAttribute('color', new BufferAttribute(new Uint8Array(m.nv * 4 * n).fill(255), 4, true)); g.setIndex(new BufferAttribute(idx, 1)); return g;
}
// Under a walkway nobody would be seen from above, so those shine through it: drawn once more in front of everything, half clear, nearest surface first.
const THROUGH = /* glsl */`gl_Position.z = (gl_Position.z / gl_Position.w * .02 - .97) * gl_Position.w; }`, front = vs => vs.replace(/\}\s*$/, THROUGH);
// hides: the layer of what hides moving things behind it
export async function addPlayers(M, data, env, hides) {
  const at = data.at[M.id]; if (!at) return; const who = await unfold(data), own = x => (M.disposables.push(x), x); M.players = [];
  const storey = ([x, y, z]) => { const p = M.toWorld(x, y, z); let b = null, d = 1e9; for (const l of Object.keys(M.levels)) { const f = M.heightAt(l, p.x, p.z), e = f < 0 ? 1e6 : Math.abs(f - p.y); if (e < d) { d = e; b = l; } } return b; };
  for (const side of Object.keys(at)) for (const [name, L] of Object.entries(M.levels)) {
    const here = at[side].filter(p => storey(p) === name); if (!here.length) continue;
    const floor = L.meshes.find(o => o.material.fragmentShader === X.MODEL_FS && o.material.uniforms.uPlaster.value === 0 && !('LEAVES' in o.material.defines) && !('SWAY' in o.material.defines)); if (!floor) continue;
    const g = own(crowd(who[side], data.q, here, M)), t = own(new Texture(who[side].tex)); t.colorSpace = SRGBColorSpace; t.flipY = false; t.generateMipmaps = true; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.anisotropy = env.aniso; t.needsUpdate = true;
    // the same paint and light as the floor they stand on, but lifted: dark kit would be a black speck from this far up
    const from = floor.material, plain = { ...PM, blending: CustomBlending, side: FrontSide }, mat = own(new ShaderMaterial({ vertexShader: from.vertexShader, fragmentShader: from.fragmentShader, defines: { ...from.defines }, ...plain, uniforms: { ...from.uniforms, tMap: U(t), uHasMap: U(1), uUvM: U(new Matrix3()), uLiftC: U(new Vector2(.8, 1.75)), uLow: U(.8) } }));
    const roofed = here.filter(([x, y, z]) => { const p = M.toWorld(x, y, z); return M.heightAt(name, p.x, p.z) > p.y + .8; });
    const shared = { uLift: L.uLift, uSkirt: U(new Vector2(-1, 1)), uAlpha: L.uAlpha }, dep = own(new ShaderMaterial({ vertexShader: X.DEPTH_VS, fragmentShader: X.DEPTH_FS, side: 2, uniforms: shared })), pre = own(new ShaderMaterial({ vertexShader: X.DEPTH_VS, fragmentShader: X.HEIGHT_FS, colorWrite: false, uniforms: shared }));
    const mk = (mt, list, order) => { const o = new Mesh(g, mt); o.matrixAutoUpdate = false; o.frustumCulled = false; o.renderOrder = order; o.player = side; list.push(o); M.players.push(o); return o; }, lower = name === 'lower';
    mk(mat, L.meshes, lower ? 2 : 4); mk(pre, L.meshes, 0).layers.set(hides); mk(pre, L.pre, lower ? 1 : 3).visible = false; mk(dep, L.casts, 0).airy = true; // nobody is a floor to stand on
    if (roofed.length) {
      const near = own(crowd(who[side], data.q, roofed, M)), first = own(new ShaderMaterial({ vertexShader: front(X.DEPTH_VS), fragmentShader: X.HEIGHT_FS, colorWrite: false, uniforms: shared })), clear = own(mat.clone()); clear.uniforms = mat.uniforms; clear.vertexShader = front(mat.vertexShader); clear.fragmentShader = mat.fragmentShader.replace(/\}\s*$/, 'gl_FragColor *= .6; }'); clear.depthWrite = false;
      for (const [mt, order] of [[first, 5], [clear, 6]]) mk(mt, L.meshes, order).geometry = near;
    }
  }
  M.all = Object.values(M.levels).flatMap(l => [...l.meshes, ...l.pre]); M.casts = Object.values(M.levels).flatMap(l => l.casts);
}
