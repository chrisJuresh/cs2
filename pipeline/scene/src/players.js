// The players on the spawn points: one posed CT and one T (pipeline/players), copied to every spawn of a map and lit like the rest of it.
import { BufferAttribute, BufferGeometry, DoubleSide, FrontSide, CustomBlending, LinearFilter, LinearMipmapLinearFilter, Matrix3, Mesh, SRGBColorSpace, ShaderMaterial, Texture, Vector2, Vector3 } from 'three';
import * as X from './shaders.js';
import { MeshoptDecoder } from 'meshoptimizer/decoder';
import { PM } from './throws.js';
import { RAD, S } from './util.js';
import { unbase64, unpack } from './glb.js';

const LIFT = { ct: [.82, 1.5], t: [.88, 1.3] }; // the rest of the map has .9, 1.17; dark kit needs more to be seen from far up
const U = value => ({ value });
const picture = s => createImageBitmap(new Blob([unbase64(s.split(',')[1])], { type: 'image/webp' }), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
let kit; // both players, unpacked once for all maps
function unfold(data) {
  return kit || (kit = MeshoptDecoder.ready.then(async () => { const o = {}; for (const [who, m] of Object.entries(data.who)) {
    const a = (k, n, st, mode) => unpack(m[k], n, st, mode).buffer;
    o[who] = { ...m, p: new Int16Array(a('p', m.nv, 8, 'ATTRIBUTES')), n: new Int8Array(a('n', m.nv, 4, 'ATTRIBUTES')), u: new Uint16Array(a('u', m.nv, 4, 'ATTRIBUTES')), i: new Uint32Array(a('i', m.ni, 4, 'TRIANGLES')), tex: await picture(m.tex), ground: await picture(m.ground) };
  } return o; }));
}
// The floor of the model is a little simpler than the real one. Higher up is water, and they stand in it
function stand(M, x, y, z, v) { M.toWorld(x, y, z, v); const f = M.floorAt(v.x, v.z, v.y); if (f != null && f - v.y < .06 && v.y - f < .2) v.y = f; }
// The shade each of them leaves on the ground, as small sheets that follow it.
const CELLS = 12;
function sheets(at, reach, M) {
  const w = CELLS + 1, n = at.length, pos = new Float32Array(w * w * 3 * n), nor = new Int8Array(w * w * 4 * n), uv = new Uint16Array(w * w * 2 * n), col = new Uint8Array(w * w * 4 * n).fill(255), idx = [], v = new Vector3(), k = reach * S;
  at.forEach(([x, y, z, yaw], j) => { stand(M, x, y, z, v); const c = Math.cos(yaw * RAD), s = Math.sin(yaw * RAD);
    for (let b = 0; b < w; b++) for (let a = 0; a < w; a++) { const i = (j * w + b) * w + a, p = a / CELLS * 2 - 1, q = b / CELLS * 2 - 1, X = v.x + (p * c - q * s) * k, Z = v.z - (p * s + q * c) * k, f = M.floorAt(X, Z, v.y), d = f == null ? -9 : f - v.y;
      pos[i * 3] = X; pos[i * 3 + 1] = Math.abs(d) < .3 ? f : v.y; pos[i * 3 + 2] = Z; nor[i * 4 + 1] = 127; uv[i * 2] = (p + 1) * 32767; uv[i * 2 + 1] = (1 - q) * 32767; if (d <= -.3) col[i * 4] = 0; // past an edge there is no ground to shade. Above are walls and roofs, and this lies under them
      if (a < CELLS && b < CELLS) idx.push(i, i + 1, i + w, i + 1, i + w + 1, i + w); } });
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(pos, 3)); g.setAttribute('normal', new BufferAttribute(nor, 4, true)); g.setAttribute('uv', new BufferAttribute(uv, 2, true)); g.setAttribute('color', new BufferAttribute(col, 4, true)); g.setIndex(idx); return g;
}
// Takes away as much light as the body keeps off: most of the sky's, less of the sun's, which has its own shadow.
const SHADE = /* glsl */`
  float k = mix(1., texture2D(tMap, vUv).r, vC.r); k = pow(k, 2.3); vec3 sunny = uSunCol * nl * sh, w = vec3(.2126, .7152, .0722);
  gl_FragColor = vec4(0., 0., 0., 1. - dot(sunny * mix(k, 1., .6) + fill * k, w) / max(dot(sunny + fill, w), 1e-5)) * uAlpha; }`;
const NEARER = /* glsl */`vec4 b = projectionMatrix * viewMatrix * vec4(w.xyz + normalize(cameraPosition - w.xyz) * .07, 1.); gl_Position.z = b.z / b.w * gl_Position.w; }`; // wins from the floor it lies on
// Everyone of one side on one storey, as a single mesh.
function crowd(m, q, at, M) {
  const n = at.length, pos = new Float32Array(m.nv * 3 * n), nor = new Int8Array(m.nv * 4 * n), uv = new Uint16Array(m.nv * 2 * n), col = new Uint8Array(m.nv * 4 * n).fill(255), idx = new Uint32Array(m.ni * n), v = new Vector3(), k = q * S;
  at.forEach(([x, y, z, yaw], j) => {
    stand(M, x, y, z, v);
    const c = Math.cos(yaw * RAD), s = Math.sin(yaw * RAD), o = j * m.nv;
    for (let i = 0; i < m.nv; i++) { const a = m.p[i * 4], b = m.p[i * 4 + 1], A = m.n[i * 4], B = m.n[i * 4 + 1], t = (o + i) * 3, r = (o + i) * 4; // stored as forward, left, up
      pos[t] = v.x + (a * c - b * s) * k; pos[t + 1] = v.y + m.p[i * 4 + 2] * k; pos[t + 2] = v.z - (a * s + b * c) * k; nor[r] = A * c - B * s; nor[r + 1] = m.n[i * 4 + 2]; nor[r + 2] = -(A * s + B * c); col[r + 3] = m.n[i * 4 + 3] * 2; } // the last one: how open to the light this bit of the body is
    uv.set(m.u, o * 2); for (let i = 0; i < m.ni; i++) idx[j * m.ni + i] = m.i[i] + o;
  });
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(pos, 3)); g.setAttribute('normal', new BufferAttribute(nor, 4, true)); g.setAttribute('uv', new BufferAttribute(uv, 2, true)); g.setAttribute('color', new BufferAttribute(col, 4, true)); g.setIndex(new BufferAttribute(idx, 1)); return g;
}
// Under a walkway nobody would be seen from above, so those shine through it: drawn once more in front of everything, half clear, nearest surface first.
const THROUGH = /* glsl */`gl_Position.z = (gl_Position.z / gl_Position.w * .02 - .97) * gl_Position.w; }`, front = vs => vs.replace(/\}\s*$/, THROUGH);
// hides: the layer of what hides moving things behind it
export async function addPlayers(M, data, env, hides) {
  const at = data.at[M.id]; if (!at) return; const who = await unfold(data), own = x => (M.disposables.push(x), x); M.players = [];
  const storey = ([x, y, z]) => { const p = M.toWorld(x, y, z); let b = null, d = 1e9; for (const l of Object.keys(M.levels)) { const f = M.heightAt(l, p.x, p.z), e = f < 0 ? 1e6 : Math.abs(f - p.y); if (e < d) { d = e; b = l; } } return b; };
  for (const side of Object.keys(at)) for (const [name, L] of Object.entries(M.levels)) {
    const here = at[side].filter(p => storey(p) === name); if (!here.length) continue;
    const floor = L.live ? { material: L.live } : L.meshes.find(o => o.material.fragmentShader === X.MODEL_FS && o.material.uniforms.uPlaster.value === 0 && !('LEAVES' in o.material.defines) && !('SWAY' in o.material.defines)); if (!floor) continue; const page = (m, solid) => { if (env.fast) m.fragmentShader = env.finish(m.fragmentShader, !solid); return m; }; // with stored light everything is drawn straight to the page
    const g = own(crowd(who[side], data.q, here, M)), t = own(new Texture(who[side].tex)); t.colorSpace = SRGBColorSpace; t.flipY = false; t.generateMipmaps = true; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.anisotropy = env.aniso; t.needsUpdate = true;
    // the same paint and light as the floor they stand on, a little lifted
    const from = floor.material, plain = { ...PM, blending: CustomBlending, side: FrontSide }, mat = own(new ShaderMaterial({ vertexShader: from.vertexShader, fragmentShader: from.fragmentShader, defines: { ...from.defines }, ...plain, uniforms: { ...from.uniforms, tMap: U(t), uHasMap: U(1), uUvM: U(new Matrix3()), uLiftC: U(new Vector2(...LIFT[side])), uLow: U(.8) } }));
    const roofed = here.filter(([x, y, z]) => { const p = M.toWorld(x, y, z); return M.heightAt(name, p.x, p.z) > p.y + .8; });
    const shared = { uLift: L.uLift, uSkirt: U(new Vector2(-1, 1)), uAlpha: L.uAlpha }, dep = own(new ShaderMaterial({ vertexShader: X.DEPTH_VS, fragmentShader: X.DEPTH_FS, side: 2, uniforms: shared })), pre = own(new ShaderMaterial({ vertexShader: X.DEPTH_VS, fragmentShader: X.HEIGHT_FS, blending: CustomBlending, colorWrite: false, uniforms: shared }));
    const mk = (mt, list, order) => { const o = new Mesh(g, mt); o.matrixAutoUpdate = false; o.frustumCulled = false; o.renderOrder = order; o.player = side; list.push(o); M.players.push(o); return o; }, lower = name === 'lower';
    const gt = own(new Texture(who[side].ground)); gt.flipY = false; gt.generateMipmaps = false; gt.minFilter = gt.magFilter = LinearFilter; gt.needsUpdate = true;
    const under = own(new ShaderMaterial({ vertexShader: from.vertexShader.replace(/\}\s*$/, NEARER), fragmentShader: from.fragmentShader.replace(/vec3 L = uSunCol[\s\S]*$/, SHADE), defines: { ...from.defines }, ...plain, side: DoubleSide, depthWrite: false, uniforms: { ...mat.uniforms, tMap: U(gt) } }));
    mk(under, L.meshes, lower ? 2.1 : 4.1).geometry = own(sheets(here, data.reach, M));
    page(under); mk(pre, L.meshes, 0).layers.set(hides); mk(pre, L.pre, lower ? 1 : 3).visible = false; mk(dep, L.casts, 0).airy = true; // nobody is a floor to stand on
    if (roofed.length) {
      const near = own(crowd(who[side], data.q, roofed, M)), first = own(new ShaderMaterial({ vertexShader: front(X.DEPTH_VS), fragmentShader: X.HEIGHT_FS, blending: CustomBlending, colorWrite: false, uniforms: shared })), clear = own(mat.clone()); clear.uniforms = mat.uniforms; clear.vertexShader = front(mat.vertexShader); clear.fragmentShader = mat.fragmentShader.replace(/\}\s*$/, 'gl_FragColor *= .6; }'); clear.depthWrite = false; page(clear);
      for (const [mt, order] of [[first, 5], [clear, 6]]) mk(mt, L.meshes, order).geometry = near;
    }
    mk(page(mat, true), L.meshes, lower ? 2.2 : 4.2);
  }
  M.all = Object.values(M.levels).flatMap(l => [...l.meshes, ...l.pre]); M.casts = Object.values(M.levels).flatMap(l => l.casts);
}
