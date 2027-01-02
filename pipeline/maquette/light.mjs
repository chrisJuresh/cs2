// Simplifies and packs the parts that only cast shade, with the sky maps, into models/<map>-light.js.
import fs from 'fs'; import sharp from 'sharp'; import {MeshoptEncoder as E, MeshoptSimplifier as S} from 'meshoptimizer';
await E.ready; await S.ready; const [,, mf, outFile] = process.argv, man = JSON.parse(fs.readFileSync(mf)), b64 = a => Buffer.from(a).toString('base64');
const rd = (f, T) => { const b = fs.readFileSync(f); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); }, bag = man.bag || 'MAQUETTE_LIGHT', out = {frame: man.frame, parts: [], sky: {}};
for (const p of man.parts) {
  const pos = rd(p.file + '.v', Float32Array); let idx = rd(p.file + '.i', Uint32Array); if (!idx.length) continue; const from = idx.length / 3; let e = 0;
  // shade is soft, so a few units of error never show; loose crumbs go
  idx = S.simplifyPrune(idx, pos, 3, 20 / S.getScale(pos, 3)); for (let err = 3; err < 26 && idx.length > man.target * 3; err *= 1.5) [idx, e] = S.simplify(idx, pos, 3, man.target * 3, err, ['ErrorAbsolute', 'Prune']);
  const [remap, n] = E.reorderMesh(idx, true, true), mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9]; for (let i = 0; i < remap.length; i++) if (remap[i] !== 0xffffffff) for (let k = 0; k < 3; k++) { mn[k] = Math.min(mn[k], pos[i * 3 + k]); mx[k] = Math.max(mx[k], pos[i * 3 + k]); }
  const q = Math.max(...mx.map((x, k) => x - mn[k])) / 65535 || 1, P = new Uint16Array(n * 4); for (let i = 0; i < remap.length; i++) if (remap[i] !== 0xffffffff) for (let k = 0; k < 3; k++) P[remap[i] * 4 + k] = Math.round(Math.round((pos[i * 3 + k] - mn[k]) / 2) * 2 / q);
  out.parts.push({when: p.name, min: mn, q, nv: n, ni: idx.length, v: b64(E.encodeGltfBuffer(new Uint8Array(P.buffer), n, 8, 'ATTRIBUTES')), i: b64(E.encodeGltfBuffer(new Uint8Array(idx.buffer, idx.byteOffset, idx.byteLength), idx.length, 4, 'TRIANGLES'))});
  console.log('   ', p.name, from, '->', idx.length / 3, 'error', e.toFixed(1), 'KB', Math.round((out.parts.at(-1).v.length + out.parts.at(-1).i.length) / 1024));
}
for (const lv in man.sky) out.sky[lv] = 'data:image/webp;base64,' + b64(await sharp(man.sky[lv]).webp({quality: 82, effort: 6}).toBuffer());
fs.writeFileSync(outFile, `(window.${bag}=window.${bag}||{})[${JSON.stringify(man.map)}]=${JSON.stringify(out)};\n`); console.log('   ', man.map, 'light KB', Math.round(fs.statSync(outFile).size / 1024));
