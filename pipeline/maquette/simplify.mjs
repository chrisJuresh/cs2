// Simplify one mesh handed over by finish.py: position + colour vertices, keeps colour seams.
import fs from 'fs'; import {MeshoptSimplifier as S} from 'meshoptimizer';
await S.ready; const f = process.argv[2], j = JSON.parse(fs.readFileSync(f + '.json'));
const rd = (e, T) => { const b = fs.readFileSync(f + e); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
const v = rd('.v', Float32Array), pos = new Float32Array(j.nv * 3), col = new Float32Array(j.nv * 3), cls = new Uint8Array(fs.readFileSync(f + '.c')), lock = new Uint8Array(j.nv); let idx = rd('.i', Uint32Array);
for (let i = 0; i < j.nv; i++) for (let k = 0; k < 3; k++) { pos[i * 3 + k] = v[i * 6 + k]; col[i * 3 + k] = v[i * 6 + 3 + k]; }
// corners shared by textured and plain faces stay on their seam
const rp = S.generatePositionRemap(pos, 3), seen = new Uint8Array(j.nv); for (let i = 0; i < j.nv; i++) seen[rp[i]] |= 1 << cls[i]; for (let i = 0; i < j.nv; i++) lock[i] = seen[rp[i]] === 3 ? 2 : 0;
let err = j.err, e = 0;
idx = S.simplifyPrune ? S.simplifyPrune(idx, pos, 3, 6 / S.getScale(pos, 3)) : idx;
for (let r = 0; r < 6 && idx.length > j.target * 3; r++, err *= 1.45) {
  // colour difference of 0.1 weighs like about 0.4 units
  const w = 5 / S.getScale(pos, 3); [idx, e] = S.simplifyWithAttributes(idx, pos, 3, col, 3, [w, w, w], lock, j.target * 3, err, ['ErrorAbsolute', 'Prune', 'Permissive']);
  if (idx.length > j.target * 3) idx = S.simplifyPrune(idx, pos, 3, 5 * (r + 1.5) / S.getScale(pos, 3));
}
console.log('    target', j.target, 'got', idx.length / 3, 'error', (e).toFixed(2)); fs.writeFileSync(f + '.o', Buffer.from(idx.buffer, idx.byteOffset, idx.byteLength));
