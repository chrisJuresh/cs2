// Makes a rough stand-in model from the radar image, in the same GLB format as the real ones.
// Output goes to F:/cs2-data/maquette/standin/<map>.js so it never touches the real models.
import fs from 'fs'; import vm from 'vm'; import path from 'path'; import { PNG } from 'pngjs';
import { MeshoptEncoder as E } from 'meshoptimizer/encoder';
const WT = path.resolve(import.meta.dirname, '../../..'), OUT = 'F:/cs2-data/maquette/standin';
const w = {}; vm.runInNewContext(fs.readFileSync(WT + '/data.js', 'utf8'), { window: w });
await E.ready; fs.mkdirSync(OUT, { recursive: true });
const N = 256;

function level(map, png, pts, ov) {
  const im = PNG.sync.read(fs.readFileSync(png)), step = im.width / N, u = 1024 / N * ov.s;
  const play = new Uint8Array(N * N), rgb = new Float32Array(N * N * 3);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const i = ((y + .5) * step | 0) * im.width + ((x + .5) * step | 0) << 2, a = im.data[i + 3];
    play[y * N + x] = a > 200 && im.data[i] + im.data[i + 1] + im.data[i + 2] < 700 ? 1 : 0;
    for (let k = 0; k < 3; k++) rgb[(y * N + x) * 3 + k] = Math.pow(Math.min(1, im.data[i + k] / 255 * 1.25 + .16), 2.2);
  }
  const X = x => ov.x + x * u, Y = y => ov.y - y * u, fl = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    let s = 0, t = 0; for (const p of pts) { const d = (p[0] - X(x + .5)) ** 2 + (p[1] - Y(y + .5)) ** 2 + 400, q = 1 / (d * d); s += q; t += q * p[2]; } fl[y * N + x] = Math.round(t / s / 4) * 4;
  }
  const near = (x, y, r) => { for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) { const a = x + i, b = y + j; if (a >= 0 && b >= 0 && a < N && b < N && i * i + j * j <= r * r + 1 && play[b * N + a]) return 1; } return 0; };
  const kind = new Uint8Array(N * N), top = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = y * N + x; kind[i] = play[i] ? 1 : near(x, y, 4) ? 2 : 0; top[i] = kind[i] === 2 ? fl[i] + 112 : fl[i]; }
  const base = Math.min(...pts.map(p => p[2])) - 70, parts = { detail: [], walls: [], caps: [] };
  const quad = (part, a, b, c, d, n, col, ao) => parts[part].push({ v: [a, b, c, d], n, col, ao });
  const pale = [.72, .68, .61], side = [.62, .58, .52];
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const i = y * N + x; if (!kind[i]) continue; const z = top[i], x0 = X(x), x1 = X(x + 1), y0 = Y(y), y1 = Y(y + 1);
    let occ = 0; if (kind[i] === 1) for (let b = -3; b <= 3; b++) for (let a = -3; a <= 3; a++) { const j = (y + b) * N + x + a; if (kind[j] === 2) occ++; }
    quad(kind[i] === 1 ? 'detail' : 'caps', [x0, y1, z], [x1, y1, z], [x1, y0, z], [x0, y0, z], [0, 0, 1], kind[i] === 1 ? [rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]] : pale, 1 - occ / 49 * .75);
    for (const [dx, dy, a, b, n] of [[1, 0, [x1, y1], [x1, y0], [1, 0, 0]], [-1, 0, [x0, y0], [x0, y1], [-1, 0, 0]], [0, -1, [x1, y0], [x0, y0], [0, 1, 0]], [0, 1, [x0, y1], [x1, y1], [0, -1, 0]]]) {
      const cx = x + dx, cy = y + dy, j = cy * N + cx, k = cx < 0 || cy < 0 || cx >= N || cy >= N ? 0 : kind[j], lo = k ? top[j] : base;
      if (lo < z - .5) quad('walls', [...a, lo], [...b, lo], [...b, z], [...a, z], n, side, k ? .72 : .9);
    }
  }
  return { parts, base };
}

for (const map of process.argv.slice(2)) {
  const M = w.OPENING_BOOK.maps['de_' + map], ov = M.ov, P = [];
  for (const L of M.lineups) { P.push(L.stand); if (L.type === 'smoke' || L.type === 'molotov') P.push(L.land); } for (const s of ['ct', 't']) for (const p of M.sides[s].pos) P.push([p.x, p.y, p.z]);
  const lv = { upper: level(map, `${WT}/assets/${map}-radar.png`, ov.low == null ? P : P.filter(p => p[2] >= ov.low), ov) };
  if (ov.low != null) lv.lower = level(map, `${WT}/assets/${map}-lower.png`, P.filter(p => p[2] < ov.low), ov);
  const bin = [], views = [], acc = [], meshes = [], nodes = []; let off = 0, raw = 0, tris = 0;
  const view = (enc, stride, count, mode, target) => { const pad = (4 - enc.length % 4) % 4; bin.push(Buffer.from(enc), Buffer.alloc(pad)); const size = stride * count;
    views.push({ buffer: 1, byteOffset: raw, byteLength: size, ...(mode === 'ATTRIBUTES' ? { byteStride: stride } : {}), target, extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: off, byteLength: enc.length, byteStride: stride, mode, count } } }); off += enc.length + pad; raw += size + (4 - size % 4) % 4; return views.length - 1; };
  let mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9]; const roots = [];
  for (const [name, L] of Object.entries(lv)) {
    const kids = [];
    for (const [part, q] of Object.entries(L.parts)) {
      const n = q.length * 4, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9], g = v => [v[0] * .01, v[2] * .01, -v[1] * .01];
      for (const f of q) for (const v of f.v) { const p = g(v); for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], p[k]); hi[k] = Math.max(hi[k], p[k]); mn[k] = Math.min(mn[k], v[k]); mx[k] = Math.max(mx[k], v[k]); } }
      const s = Math.max(...hi.map((h, k) => h - lo[k])) / 65535, pos = new Uint16Array(n * 4), nor = new Int8Array(n * 4), col = new Uint8Array(n * 4), idx = new Uint32Array(q.length * 6);
      q.forEach((f, i) => { f.v.forEach((v, j) => { const p = g(v), o = (i * 4 + j) * 4; for (let k = 0; k < 3; k++) pos[o + k] = Math.round((p[k] - lo[k]) / s); const m = g(f.n); for (let k = 0; k < 3; k++) { nor[o + k] = Math.round(m[k] * 100 * 127); col[o + k] = Math.min(255, f.col[k] * 255); } col[o + 3] = f.ao * 255; }); idx.set([0, 1, 2, 0, 2, 3].map(k => k + i * 4), i * 6); });
      tris += q.length * 2; const B = a => new Uint8Array(a.buffer), at = (a, type, comp, norm, extra = {}) => { const v = view(E.encodeVertexBuffer(B(a), n, a.BYTES_PER_ELEMENT * 4), a.BYTES_PER_ELEMENT * 4, n, 'ATTRIBUTES', 34962); acc.push({ bufferView: v, componentType: comp, count: n, type, ...(norm ? { normalized: true } : {}), ...extra }); return acc.length - 1; };
      const A = { POSITION: at(pos, 'VEC3', 5123, false, { min: [0, 0, 0], max: hi.map((h, k) => Math.round((h - lo[k]) / s)) }), NORMAL: at(nor, 'VEC3', 5120, true), COLOR_0: at(col, 'VEC4', 5121, true) };
      const iv = view(E.encodeIndexBuffer(B(idx), idx.length, 4), 4, idx.length, 'TRIANGLES', 34963); acc.push({ bufferView: iv, componentType: 5125, count: idx.length, type: 'SCALAR' });
      meshes.push({ primitives: [{ attributes: A, indices: acc.length - 1 }] }); nodes.push({ name: part, mesh: meshes.length - 1, translation: lo, scale: [s, s, s] }); kids.push(nodes.length - 1);
    }
    nodes.push({ name, children: kids }); roots.push(nodes.length - 1);
  }
  const data = Buffer.concat(bin), json = { asset: { version: '2.0' }, extensionsUsed: ['EXT_meshopt_compression', 'KHR_mesh_quantization'], extensionsRequired: ['EXT_meshopt_compression', 'KHR_mesh_quantization'], scene: 0, scenes: [{ nodes: roots, extras: { map, bounds: { min: mn, max: mx }, floor: mn[2] } }], nodes, meshes, accessors: acc, bufferViews: views, buffers: [{ byteLength: data.length }, { byteLength: raw, extensions: { EXT_meshopt_compression: { fallback: true } } }] };
  let js = Buffer.from(JSON.stringify(json)); js = Buffer.concat([js, Buffer.alloc((4 - js.length % 4) % 4, 32)]);
  const h = Buffer.alloc(20), h2 = Buffer.alloc(8); h.writeUInt32LE(0x46546C67, 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + js.length + data.length, 8); h.writeUInt32LE(js.length, 12); h.writeUInt32LE(0x4E4F534A, 16); h2.writeUInt32LE(data.length, 0); h2.writeUInt32LE(0x004E4942, 4);
  const glb = Buffer.concat([h, js, h2, data]); fs.writeFileSync(`${OUT}/${map}.js`, `(window.MAQUETTE_MODELS=window.MAQUETTE_MODELS||{})["${map}"]="${glb.toString('base64')}";`);
  console.log(map, tris, 'tris', (glb.length / 1e6).toFixed(2), 'MB', mn.map(Math.round), mx.map(Math.round));
}
