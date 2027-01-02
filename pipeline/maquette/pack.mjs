// Pack the meshes of one map into a quantised, meshopt-compressed GLB inside a classic script.
import fs from 'fs'; import sharp from 'sharp'; import {MeshoptEncoder as E} from 'meshoptimizer';
await E.ready; const [,, mf, outFile] = process.argv, man = JSON.parse(fs.readFileSync(mf));
const g = {asset: {version: '2.0'}, extensionsUsed: ['EXT_meshopt_compression', 'KHR_mesh_quantization', 'EXT_texture_webp'], extensionsRequired: ['EXT_meshopt_compression', 'KHR_mesh_quantization', 'EXT_texture_webp'], scene: 0, scenes: [{nodes: [], extras: {map: man.map, bounds: man.bounds, floor: man.floor}}], nodes: [], meshes: [], materials: [], accessors: [], bufferViews: [], buffers: [{byteLength: 0}, {byteLength: 0, extensions: {EXT_meshopt_compression: {fallback: true}}}], images: [], textures: [], samplers: [{magFilter: 9729, minFilter: 9987, wrapS: 33071, wrapT: 33071}]};
const chunks = []; let off = 0, voff = 0, sizes = {};
const put = b => { const o = off; chunks.push(b); off += b.length; const p = (4 - off % 4) % 4; if (p) { chunks.push(Buffer.alloc(p)); off += p; } return o; };
const view = (data, count, stride, mode, target) => { const enc = E.encodeGltfBuffer(data, count, stride, mode), o = put(Buffer.from(enc)); g.bufferViews.push({buffer: 1, byteOffset: voff, byteLength: count * stride, ...(mode === 'ATTRIBUTES' ? {byteStride: stride} : {}), target, extensions: {EXT_meshopt_compression: {buffer: 0, byteOffset: o, byteLength: enc.length, byteStride: stride, count, mode}}}); voff += count * stride + (4 - count * stride % 4) % 4; return g.bufferViews.length - 1; };
const rd = (f, T) => { const b = fs.readFileSync(f); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
const b = man.bounds, S = .01, org = [b.min[0], b.min[2], -b.max[1]], ext = Math.max(b.max[0] - b.min[0], b.max[1] - b.min[1], b.max[2] - b.min[2]) + 2, q = Math.max(ext / 65535, .2);
let tris = 0;
for (const L of man.levels) {
  const top = {name: L.name, children: []}; g.scenes[0].nodes.push(g.nodes.length); g.nodes.push(top);
  const picture = async (f, name, quality) => { const webp = await sharp(f).webp({quality, effort: 6}).toBuffer(); g.bufferViews.push({buffer: 0, byteOffset: put(webp), byteLength: webp.length}); g.images.push({mimeType: 'image/webp', bufferView: g.bufferViews.length - 1}); g.textures.push({sampler: 0, extensions: {EXT_texture_webp: {source: g.images.length - 1}}}); sizes[name] = webp.length; return g.textures.length - 1; };
  const floorTex = await picture(L.tex, L.name + ' webp', man.levels.length > 1 ? 84 : 90);
  for (const m of L.meshes) {
    if (!m.ni) continue; const tex = m.tex ? await picture(m.tex, L.name + ' walls webp', 74) : floorTex, v = rd(m.file + '.v', Float32Array), idx0 = rd(m.file + '.i', Uint32Array), start = off; tris += m.ni / 3;
    const [remap, unique] = E.reorderMesh(idx0, true, true); const idx = idx0, n = unique;
    const P = new Uint16Array(n * 4), N = new Int8Array(n * 4), C = new Uint8Array(n * 4), U = new Uint16Array(n * 2), mn = [65535, 65535, 65535], mx = [0, 0, 0];
    for (let i = 0; i < m.nv; i++) { const r = remap[i]; if (r === 0xffffffff) continue; const o = i * 12, p = [v[o], v[o + 2], -v[o + 1]], nn = [v[o + 3], v[o + 5], -v[o + 4]];
      for (let k = 0; k < 3; k++) { const x = Math.round((p[k] - org[k]) / q); P[r * 4 + k] = x; mn[k] = Math.min(mn[k], x); mx[k] = Math.max(mx[k], x); N[r * 4 + k] = Math.max(-127, Math.min(127, Math.round(nn[k] * 127 / 6) * 6 || 0)); }
      for (let k = 0; k < 4; k++) C[r * 4 + k] = Math.round(Math.min(1, Math.max(0, v[o + 6 + k])) / (k < 3 ? .012 : .04)) * (k < 3 ? 3.06 : 10.2);
      for (let k = 0; k < 2; k++) U[r * 2 + k] = Math.min(65535, Math.round(Math.min(1, Math.max(0, v[o + 10 + k])) * 4096) * 16); }
    const acc = a => { g.accessors.push(a); return g.accessors.length - 1; }, u8 = a => new Uint8Array(a.buffer);
    const at = {POSITION: acc({bufferView: view(u8(P), n, 8, 'ATTRIBUTES', 34962), componentType: 5123, count: n, type: 'VEC3', min: mn, max: mx}), NORMAL: acc({bufferView: view(u8(N), n, 4, 'ATTRIBUTES', 34962), componentType: 5120, normalized: true, count: n, type: 'VEC3'}), COLOR_0: acc({bufferView: view(u8(C), n, 4, 'ATTRIBUTES', 34962), componentType: 5121, normalized: true, count: n, type: 'VEC4'})};
    if (m.uv) at.TEXCOORD_0 = acc({bufferView: view(u8(U), n, 4, 'ATTRIBUTES', 34962), componentType: 5123, normalized: true, count: n, type: 'VEC2'});
    const small = n < 65536, ib = small ? new Uint16Array(idx) : idx, ia = acc({bufferView: view(u8(ib), idx.length, small ? 2 : 4, 'TRIANGLES', 34963), componentType: small ? 5123 : 5125, count: idx.length, type: 'SCALAR'});
    g.materials.push({name: m.name, pbrMetallicRoughness: {metallicFactor: 0, roughnessFactor: 1, ...(m.uv ? {baseColorTexture: {index: tex}} : {})}});
    g.meshes.push({name: m.name, primitives: [{attributes: at, indices: ia, material: g.materials.length - 1}]}); top.children.push(g.nodes.length); g.nodes.push({name: m.name, mesh: g.meshes.length - 1, translation: org.map(x => x * S), scale: [q * S, q * S, q * S]});
    sizes[L.name + ' ' + m.name] = [m.ni / 3, n, off - start];
  }
}
const bin = Buffer.concat(chunks); g.buffers[0].byteLength = bin.length; g.buffers[1].byteLength = voff; let js = Buffer.from(JSON.stringify(g)); js = Buffer.concat([js, Buffer.alloc((4 - js.length % 4) % 4, 32)]);
const h = Buffer.alloc(20), h2 = Buffer.alloc(8); h.write('glTF'); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + js.length + bin.length, 8); h.writeUInt32LE(js.length, 12); h.write('JSON', 16); h2.writeUInt32LE(bin.length, 0); h2.writeUInt32LE(0x004e4942, 4);
const glb = Buffer.concat([h, js, h2, bin]); fs.writeFileSync(outFile, `(window.MAQUETTE_MODELS=window.MAQUETTE_MODELS||{})[${JSON.stringify(man.map)}]="${glb.toString('base64')}";\n`);
console.log('   ', man.map, 'triangles', tris, 'js MB', (fs.statSync(outFile).size / 1e6).toFixed(2), JSON.stringify(sizes));
