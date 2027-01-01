// Simplify one mesh handed over by finish.py: position + colour vertices, keeps colour seams.
import fs from 'fs'; import {MeshoptSimplifier as S} from 'meshoptimizer';
await S.ready; const f = process.argv[2], j = JSON.parse(fs.readFileSync(f + '.json'));
const rd = (e, T) => { const b = fs.readFileSync(f + e); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
const v = rd('.v', Float32Array), pos = new Float32Array(j.nv * 3), col = new Float32Array(j.nv * 3), cls = new Uint8Array(fs.readFileSync(f + '.c')), lock = new Uint8Array(j.nv); let idx = rd('.i', Uint32Array);
for (let i = 0; i < j.nv; i++) for (let k = 0; k < 3; k++) { pos[i * 3 + k] = v[i * 6 + k]; col[i * 3 + k] = v[i * 6 + 3 + k]; }
// corners shared by textured and plain faces stay on their seam
const rp = S.generatePositionRemap(pos, 3), seen = new Uint8Array(j.nv); for (let i = 0; i < j.nv; i++) seen[rp[i]] |= 1 << cls[i]; for (let i = 0; i < j.nv; i++) lock[i] = seen[rp[i]] === 3 ? 2 : 0;
let err = j.err, e = 0;
// loose stones that make up the ground stay, however small: dropping them would leave holes in the floor. Other loose pieces go by size
const up = new Uint32Array(j.nv); for (let i = 0; i < j.nv; i++) up[i] = i; const find = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
for (let i = 0; i < idx.length; i += 3) { const a = find(rp[idx[i]]); up[find(rp[idx[i + 1]])] = a; up[find(rp[idx[i + 2]])] = find(a); }
const all = new Float32Array(j.nv), own = new Float32Array(j.nv);
for (let i = 0; i < idx.length; i += 3) { const [a, b, c] = [idx[i] * 3, idx[i + 1] * 3, idx[i + 2] * 3], A = Math.abs((pos[b] - pos[a]) * (pos[c + 1] - pos[a + 1]) - (pos[c] - pos[a]) * (pos[b + 1] - pos[a + 1])), r = find(rp[idx[i]]); all[r] += A; if (cls[idx[i]]) own[r] += A; }
const floor = new Uint8Array(j.nv); for (let i = 0; i < j.nv; i++) { const r = find(rp[i]); floor[i] = own[r] > 140 && own[r] > all[r] * .2; }
// and nobody sees such a stone from below
const lo = new Float32Array(j.nv).fill(1e9), hi = new Float32Array(j.nv).fill(-1e9), size = new Float32Array(j.nv); for (const i of idx) { const r = find(rp[i]); lo[r] = Math.min(lo[r], pos[i * 3 + 2]); hi[r] = Math.max(hi[r], pos[i * 3 + 2]); size[r] = Math.max(size[r], Math.hypot(pos[i * 3] - pos[r * 3], pos[i * 3 + 1] - pos[r * 3 + 1])); }
{ const keep = []; for (let i = 0; i < idx.length; i += 3) { const [a, b, c] = [idx[i] * 3, idx[i + 1] * 3, idx[i + 2] * 3], r = find(rp[idx[i]]), u = [0, 1, 2].map(k => pos[b + k] - pos[a + k]), v = [0, 1, 2].map(k => pos[c + k] - pos[a + k]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; if (!(floor[idx[i]] && hi[r] - lo[r] < 40 && size[r] < 120 && n[2] < -.5 * Math.hypot(...n))) keep.push(idx[i], idx[i + 1], idx[i + 2]); } console.log('    floor stones lose', (idx.length - keep.length) / 3, 'undersides of', idx.length / 3); idx = new Uint32Array(keep); }
const prune = (x, most) => { const A = x.filter((_, i) => floor[x[i - i % 3]]), B = x.filter((_, i) => !floor[x[i - i % 3]]), a = A.length ? S.simplifyPrune(A, pos, 3, Math.min(most, 12) / S.getScale(pos, 3)) : A, b = B.length ? S.simplifyPrune(B, pos, 3, most / S.getScale(pos, 3)) : B, o = new Uint32Array(a.length + b.length); o.set(a); o.set(b, a.length); return o; };
idx = prune(idx, 6);
for (let r = 0; r < 7 && idx.length > j.target * 3; r++, err = Math.min(4.8, err * 1.3)) {
  // colour difference of 0.1 weighs like about 0.4 units
  const w = 5 / S.getScale(pos, 3); [idx, e] = S.simplifyWithAttributes(idx, pos, 3, col, 3, [w, w, w], lock, j.target * 3, err, ['ErrorAbsolute', 'Permissive']);
  if (idx.length > j.target * 3) idx = prune(idx, 5 * (r + 1.5));
}
{ const c = [0, 0], t = [0, 0], seen = new Set(); for (let i = 0; i < idx.length; i += 3) { const k = floor[idx[i]], q = find(rp[idx[i]]); t[k]++; if (!seen.has(q)) { seen.add(q); c[k]++; } } console.log('    other pieces', c[0], 'triangles', t[0], '| floor pieces', c[1], 'triangles', t[1]); }
console.log('    target', j.target, 'got', idx.length / 3, 'error', (e).toFixed(2)); fs.writeFileSync(f + '.o', Buffer.from(idx.buffer, idx.byteOffset, idx.byteLength));
