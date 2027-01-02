// Carries unfold.py's work in and out of the model files, through the viewer's own reader.
//   node unfold.mjs dump <map> <work>/unfold_<map>     the parts as plain arrays
import fs from 'fs'; import {createHash} from 'crypto';
globalThis.createImageBitmap ||= async () => ({}); // the pictures are not needed here
const {parseGLB, unbase64, unpack} = await import('../scene/src/glb.js');
const [,, job, map, base] = process.argv, MODELS = new URL('../../models/', import.meta.url), text = f => fs.readFileSync(new URL(f, MODELS), 'utf8');
// which model a layout belongs to: the start of the sha256 of its file, whatever git did to the line ends
const stamp = () => createHash('sha256').update(text(map + '.js').replaceAll('\r', '')).digest('hex').slice(0, 16);
const model = async () => { const s = text(map + '.js'); return (await parseGLB(unbase64(s.slice(s.indexOf('="') + 2, s.lastIndexOf('"'))))).meshes; };
const raw = a => Buffer.from(a.buffer, a.byteOffset, a.byteLength);
if (job === 'dump') {
  const meta = [], chunks = [];
  for (const m of await model()) {
    const p = m.geometry.attributes.position, n = p.count, q = new Uint16Array(n * 3), e = m.matrix.elements; for (let i = 0; i < n; i++) { q[i * 3] = p.getX(i); q[i * 3 + 1] = p.getY(i); q[i * 3 + 2] = p.getZ(i); }
    const ix = Uint32Array.from(m.geometry.index.array); meta.push({path: m.path, nv: n, ni: ix.length, scale: e[0], move: [e[12], e[13], e[14]]}); chunks.push(raw(q), raw(ix));
  }
  fs.writeFileSync(base + '.in.bin', Buffer.concat(chunks)); fs.writeFileSync(base + '.in.json', JSON.stringify({of: stamp(), parts: meta}));
}
if (job === 'pack') {
  const {MeshoptEncoder: E} = await import('meshoptimizer'), zlib = await import('zlib'); await E.ready;
  const man = JSON.parse(fs.readFileSync(base + '.out.json')), bin = fs.readFileSync(base + '.out.bin'); let o = 0;
  const take = n => { const a = new Uint8Array(bin.buffer.slice(bin.byteOffset + o, bin.byteOffset + o + n * 4)); o += n * 4; return a; }, sizes = [0, 0, 0];
  const enc = (a, n, mode, k) => { const s = Buffer.from(mode === 'ATTRIBUTES' ? E.encodeVertexBufferLevel(a, n, 4, 3, 1) : E.encodeGltfBuffer(a, n, 4, mode)).toString('base64'); sizes[k] += zlib.gzipSync(s, {level: 9}).length; return s; };
  const charts = [], u32 = n => new Uint32Array(take(n).buffer), b8 = a => new Uint8Array(a.buffer);
  const parts = man.parts.map(p => {
    if (!p) return null; // falling water keeps no light
    const {nv, ni} = p;
    const f0 = u32(nv), uv0 = u32(nv), i = u32(ni), c0 = u32(nv), [to, n] = E.reorderMesh(i, true, true), f = new Uint32Array(n), uv = new Uint32Array(n), c = new Uint32Array(n); // an order that suits the GPU
    for (let v = 0; v < nv; v++) { f[to[v]] = f0[v]; uv[to[v]] = uv0[v]; c[to[v]] = c0[v]; } charts.push(raw(c));
    return {nv: n, ni, from: enc(b8(f), n, 'INDICES', 0), uv: enc(b8(uv), n, 'ATTRIBUTES', 1), i: enc(b8(i), ni, 'TRIANGLES', 2)};
  });
  fs.writeFileSync(base + '.charts.bin', Buffer.concat(charts));
  const s = `(window.MAQUETTE_UNFOLD=window.MAQUETTE_UNFOLD||{})[${JSON.stringify(map)}]=${JSON.stringify({size: man.size, density: man.density, of: man.of, parts})};\n`; fs.writeFileSync(new URL(map + '-unfold.js', MODELS), s);
  console.log('   ', map, 'unfold KB', Math.round(s.length / 1024), 'gzipped', Math.round(zlib.gzipSync(s, {level: 9}).length / 1024), 'brotli', Math.round(zlib.brotliCompressSync(s).length / 1024), 'source/places/triangles', sizes.map(x => Math.round(x / 1024)).join(' '));
}
// node unfold.mjs check <map> <work>/unfold_<map>     the finished file, read as the viewer reads it, as plain arrays for unfold.py
if (job === 'check') {
  const w = {}; new Function('window', text(map + '-unfold.js'))(w); const U = w.MAQUETTE_UNFOLD[map], meshes = await model(), chunks = []; if (U.parts.length !== meshes.length) throw new Error('parts');
  meshes.forEach((m, k) => { const p = U.parts[k]; if (!p) return; const from = new Uint32Array(unpack(p.from, p.nv, 4, 'INDICES').buffer), i = new Uint32Array(unpack(p.i, p.ni, 4, 'TRIANGLES').buffer), n = m.geometry.attributes.position.count; if (from.some(v => v >= n) || i.some(v => v >= p.nv)) throw new Error('out of range');
    chunks.push(raw(from), unpack(p.uv, p.nv, 4, 'ATTRIBUTES'), raw(i)); });
  fs.writeFileSync(base + '.back.bin', Buffer.concat(chunks)); fs.writeFileSync(base + '.back.json', JSON.stringify({size: U.size, density: U.density, of: U.of, parts: U.parts.map(p => p && {nv: p.nv, ni: p.ni})}));
}
