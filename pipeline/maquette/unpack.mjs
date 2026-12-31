// Decode one finished model back to plain triangles in game units, for check.py.
import fs from 'fs'; import {MeshoptDecoder as D} from 'meshoptimizer';
await D.ready; const [,, file, out] = process.argv, s = fs.readFileSync(file, 'utf8'), glb = Buffer.from(s.slice(s.indexOf('="') + 2, s.lastIndexOf('"')), 'base64');
const jl = glb.readUInt32LE(12), g = JSON.parse(glb.slice(20, 20 + jl)), bin = glb.slice(28 + jl), meta = [], chunks = [];
const view = i => { const e = g.bufferViews[i].extensions.EXT_meshopt_compression, o = new Uint8Array(e.count * e.byteStride); D.decodeGltfBuffer(o, e.count, e.byteStride, bin.subarray(e.byteOffset, e.byteOffset + e.byteLength), e.mode); return o; };
for (const top of g.scenes[0].nodes) for (const c of g.nodes[top].children) {
  const n = g.nodes[c], p = g.meshes[n.mesh].primitives[0], pa = g.accessors[p.attributes.POSITION], ia = g.accessors[p.indices], P = new Uint16Array(view(pa.bufferView).buffer), I = view(ia.bufferView), ix = ia.componentType === 5123 ? new Uint16Array(I.buffer) : new Uint32Array(I.buffer), T = new Float32Array(ia.count * 3);
  for (let i = 0; i < ia.count; i++) { const v = ix[i] * 4, w = [0, 1, 2].map(k => (P[v + k] * n.scale[k] + n.translation[k]) * 100); T[i * 3] = w[0]; T[i * 3 + 1] = -w[2]; T[i * 3 + 2] = w[1]; }
  meta.push({level: g.nodes[top].name, name: n.name, tris: ia.count / 3, uv: 'TEXCOORD_0' in p.attributes}); chunks.push(Buffer.from(T.buffer)); }
fs.writeFileSync(out + '.bin', Buffer.concat(chunks)); fs.writeFileSync(out + '.json', JSON.stringify({meta, extras: g.scenes[0].extras, bytes: fs.statSync(file).size}));
