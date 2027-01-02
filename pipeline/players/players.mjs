// Makes the two posed players small and packs them with their spawn points: node players.mjs [triangles for the body] [for the rifle]  -> models/players.js
// Run players.py first. Uses the packages of ../maquette (npm install there).
import fs from 'fs'; import path from 'path'; import { createRequire } from 'module';
const req = createRequire(path.resolve(import.meta.dirname, '../maquette/package.json')), load = async n => import('file://' + req.resolve(n).replace(/\\/g, '/'));
const { MeshoptSimplifier: S, MeshoptEncoder: E } = await load('meshoptimizer'), sharp = (await load('sharp')).default; await S.ready; await E.ready;
const W = process.env.PLAYERS_WORK || 'F:/cs2-data/players', OUT = path.resolve(import.meta.dirname, '../../models/players.js'), want = [+(process.argv[2] || 2600), +(process.argv[3] || 700)], J = JSON.parse(fs.readFileSync(W + '/players.json'));
const rd = (f, T) => { const b = fs.readFileSync(f); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); }, b64 = b => Buffer.from(b.buffer, b.byteOffset, b.byteLength).toString('base64'), u8 = a => new Uint8Array(a.buffer, a.byteOffset, a.byteLength);
const Q = .02, out = { q: Q, reach: 64, who: {}, at: J.spawns }; // Q: step of the stored places, in game units
for (const [who, m] of Object.entries(J.mesh)) {
  const v = rd(`${W}/${who}.v`, Float32Array), all = rd(`${W}/${who}.i`, Uint32Array), pos = new Float32Array(m.nv * 3), att = new Float32Array(m.nv * 5), parts = [];
  for (let i = 0; i < m.nv; i++) { for (let k = 0; k < 3; k++) pos[i * 3 + k] = v[i * 9 + k]; for (let k = 0; k < 5; k++) att[i * 5 + k] = v[i * 9 + 3 + k]; }
  for (const [n, idx] of [all.subarray(0, m.body), all.subarray(m.body)].entries()) {
    let x = new Uint32Array(idx), e = 0; const goal = want[n] * 3;
    for (let err = .2; x.length > goal && err < 4; err *= 1.5) [x, e] = S.simplifyWithAttributes(x, pos, 3, att, 5, [.25, .25, .25, 9, 9], null, goal, err, ['ErrorAbsolute', 'Permissive', 'Prune']);
    console.log(who, n ? 'rifle' : 'body', idx.length / 3, '->', x.length / 3, 'triangles, off by', e.toFixed(2), 'units'); parts.push(x);
  }
  const idx = new Uint32Array(parts[0].length + parts[1].length); idx.set(parts[0]); idx.set(parts[1], parts[0].length);
  const [remap, n] = E.reorderMesh(idx, true, true), P = new Int16Array(n * 4), N = new Int8Array(n * 4), U = new Uint16Array(n * 2);
  for (let i = 0; i < m.nv; i++) { const r = remap[i]; if (r === 0xffffffff) continue; const o = i * 9, l = Math.hypot(v[o + 3], v[o + 4], v[o + 5]) || 1;
    for (let k = 0; k < 3; k++) { P[r * 4 + k] = Math.round(v[o + k] / Q); N[r * 4 + k] = Math.round(v[o + 3 + k] / l * 127); } N[r * 4 + 3] = Math.round(Math.min(1, Math.max(0, v[o + 8])) * 127); for (let k = 0; k < 2; k++) U[r * 2 + k] = Math.round(Math.min(1, Math.max(0, v[o + 6 + k])) * 65535); }
  const tex = await sharp(`${W}/${who}.png`).webp({ quality: 82, effort: 6 }).toBuffer(), enc = (a, c, st, mode) => b64(E.encodeGltfBuffer(u8(a), c, st, mode));
  out.who[who] = { nv: n, ni: idx.length, p: enc(P, n, 8, 'ATTRIBUTES'), n: enc(N, n, 4, 'ATTRIBUTES'), u: enc(U, n, 4, 'ATTRIBUTES'), i: enc(idx, idx.length, 4, 'TRIANGLES'), tex: 'data:image/webp;base64,' + tex.toString('base64'), ground: 'data:image/webp;base64,' + (await sharp(`${W}/${who}-ground.png`).webp({ lossless: true }).toBuffer()).toString('base64') };
  console.log('  ', n, 'corners, mesh', Math.round((out.who[who].p.length + out.who[who].n.length + out.who[who].u.length + out.who[who].i.length) / 1024), 'KB, texture', Math.round(tex.length / 1024), 'KB');
}
fs.writeFileSync(OUT, `(window.MAQUETTE_PLAYERS=window.MAQUETTE_PLAYERS||{}).players=${JSON.stringify(out)};\n`); console.log(path.basename(OUT), Math.round(fs.statSync(OUT).size / 1024), 'KB');
