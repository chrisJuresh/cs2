// Adds the parts of lamps, screens and lit panes that shine to models/<map>-light.js.
import fs from 'fs'; import {MeshoptEncoder as E} from 'meshoptimizer';
await E.ready; const [,, mf, file] = process.argv, man = JSON.parse(fs.readFileSync(mf)), text = fs.readFileSync(file, 'utf8'), at = text.indexOf(']=') + 2, out = JSON.parse(text.slice(at, text.lastIndexOf('}') + 1)), b64 = a => Buffer.from(a).toString('base64');
const rd = (f, T) => { const b = fs.readFileSync(f); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); }; out.glow = {};
for (const lv in man.levels) {
  const pos = rd(man.levels[lv] + '.v', Float32Array), col = rd(man.levels[lv] + '.c', Uint8Array), idx = rd(man.levels[lv] + '.i', Uint32Array); if (!idx.length) continue;
  const [remap, n] = E.reorderMesh(idx, true, true), mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9]; for (let i = 0; i < pos.length; i++) { mn[i % 3] = Math.min(mn[i % 3], pos[i]); mx[i % 3] = Math.max(mx[i % 3], pos[i]); }
  const q = Math.max(...mx.map((x, k) => x - mn[k])) / 65535 || 1, P = new Uint16Array(n * 4), C = new Uint8Array(n * 4); for (let i = 0; i < remap.length; i++) if (remap[i] !== 0xffffffff) for (let k = 0; k < 3; k++) { P[remap[i] * 4 + k] = Math.round((pos[i * 3 + k] - mn[k]) / q); C[remap[i] * 4 + k] = col[i * 3 + k]; }
  const enc = (a, s, c, m) => b64(E.encodeGltfBuffer(new Uint8Array(a.buffer, a.byteOffset, a.byteLength), c, s, m));
  const g = out.glow[lv] = {halo: man.halo[lv], ...(man.flames?.[lv]?.length && {flames: man.flames[lv]}), min: mn, q, nv: n, ni: idx.length, v: enc(P, 8, n, 'ATTRIBUTES'), c: enc(C, 4, n, 'ATTRIBUTES'), i: enc(idx, 4, idx.length, 'TRIANGLES')}; console.log('   ', lv, 'shining triangles', idx.length / 3, 'KB', Math.round((g.v.length + g.c.length + g.i.length) / 1024));
}
fs.writeFileSync(file, text.slice(0, at) + JSON.stringify(out) + ';\n'); console.log('   ', man.map, 'light KB', Math.round(fs.statSync(file).size / 1024));
