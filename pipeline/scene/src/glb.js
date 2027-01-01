// A minimal GLB reader for the maquette files: quantised attributes, EXT_meshopt_compression, embedded images.
import { BufferAttribute, BufferGeometry, InterleavedBuffer, InterleavedBufferAttribute, Matrix4, Quaternion, Vector3 } from 'three';
import { MeshoptDecoder } from 'meshoptimizer/decoder';

const TYPES = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const SIZE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

export function unbase64(s) {
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(s);
  const b = atob(s), n = b.length, a = new Uint8Array(n);
  for (let i = 0; i < n; i++) a[i] = b.charCodeAt(i);
  return a;
}

// One meshopt stream on its own, as text.
export function unpack(b64, n, stride, mode) { const a = new Uint8Array(n * stride); MeshoptDecoder.decodeGltfBuffer(a, n, stride, unbase64(b64), mode); return a; }

export async function parseGLB(bytes) {
  await MeshoptDecoder.ready;
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (dv.getUint32(0, true) !== 0x46546C67) throw new Error('Maquette: not a GLB file');
  let json, bin;
  for (let o = 12; o < bytes.byteLength;) {
    const n = dv.getUint32(o, true), t = dv.getUint32(o + 4, true), part = bytes.subarray(o + 8, o + 8 + n);
    if (t === 0x4E4F534A) json = JSON.parse(new TextDecoder().decode(part)); else if (t === 0x004E4942) bin = part;
    o += 8 + n;
  }
  const views = [], buffers = [];
  const view = i => {
    if (views[i]) return views[i];
    const v = json.bufferViews[i], x = v.extensions && (v.extensions.EXT_meshopt_compression || v.extensions.KHR_meshopt_compression);
    let data;
    if (x) {
      const src = bin.subarray(x.byteOffset || 0, (x.byteOffset || 0) + x.byteLength);
      data = new Uint8Array(x.count * x.byteStride);
      MeshoptDecoder.decodeGltfBuffer(data, x.count, x.byteStride, src, x.mode, x.filter);
    } else data = bin.slice(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength);
    return views[i] = { data, stride: (x && x.mode === 'ATTRIBUTES' ? x.byteStride : v.byteStride) || 0 };
  };
  const attr = i => {
    const a = json.accessors[i], T = TYPES[a.componentType], n = SIZE[a.type], v = view(a.bufferView), off = a.byteOffset || 0, B = T.BYTES_PER_ELEMENT;
    if (v.stride && v.stride !== n * B) {
      const key = a.bufferView + ':' + a.componentType;
      const ib = buffers[key] || (buffers[key] = new InterleavedBuffer(new T(v.data.buffer, 0, v.data.byteLength / B | 0), v.stride / B));
      return new InterleavedBufferAttribute(ib, n, off / B, !!a.normalized);
    }
    return new BufferAttribute(new T(v.data.buffer, off, a.count * n), n, !!a.normalized);
  };
  const images = await Promise.all((json.images || []).map(im => createImageBitmap(new Blob([view(im.bufferView).data], { type: im.mimeType || 'image/webp' }), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' })));
  const texOf = p => {
    const m = p.material != null && json.materials[p.material], r = m && m.pbrMetallicRoughness && m.pbrMetallicRoughness.baseColorTexture;
    if (!r) return null;
    const t = json.textures[r.index], src = (t.extensions && t.extensions.EXT_texture_webp || t).source;
    return { image: images[src], transform: r.extensions && r.extensions.KHR_texture_transform };
  };
  const out = [];
  const walk = (i, parent, path) => {
    const n = json.nodes[i], m = new Matrix4();
    if (n.matrix) m.fromArray(n.matrix); else m.compose(new Vector3(...(n.translation || [0, 0, 0])), new Quaternion(...(n.rotation || [0, 0, 0, 1])), new Vector3(...(n.scale || [1, 1, 1])));
    m.premultiply(parent); const p = [...path, n.name || ''];
    if (n.mesh != null) for (const pr of json.meshes[n.mesh].primitives) {
      const g = new BufferGeometry(), A = pr.attributes;
      g.setAttribute('position', attr(A.POSITION));
      if (A.NORMAL != null) g.setAttribute('normal', attr(A.NORMAL));
      if (A.COLOR_0 != null) g.setAttribute('color', attr(A.COLOR_0));
      if (A.TEXCOORD_0 != null) g.setAttribute('uv', attr(A.TEXCOORD_0));
      if (pr.indices != null) g.setIndex(attr(pr.indices));
      out.push({ path: p, geometry: g, matrix: m, texture: texOf(pr) });
    }
    for (const c of n.children || []) walk(c, m, p);
  };
  const scene = json.scenes[json.scene || 0];
  for (const i of scene.nodes) walk(i, new Matrix4(), []);
  return { meshes: out, extras: scene.extras || {}, images };
}
