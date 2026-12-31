"""Read a map's world.glb and write its drawable triangles near the playable area, in game units,
with texture coordinates and one averaged albedo per triangle. Output work/soup_<map>.npz (P, U, C, M) and work/mats_<map>.json."""
import json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np
from common import K, WORK, glb_path, site_data, SITE
cv2.setNumThreads(1)
SKIP = re.compile(r"tools?(nodraw|clip|trigger|block|invis|skybox|sky)|^sky|occluder|lightshaft|steam_\d|dust_00\d|retakes_blocker|skylight_tint|glow_001|godray|volumetric|^fog|particle|light_?cone|bombsite_tag", re.I)
SKIPNODE = re.compile(r"^(brush_blocker|retake_)")
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
TEX = 256

class Glb:
    def __init__(s, path):
        mm = np.memmap(path, np.uint8, "r"); n = int(np.frombuffer(mm[12:16], np.uint32)[0])
        s.g = json.loads(bytes(mm[20:20 + n])); s.b = mm[20 + n + 8:]
    def acc(s, i):
        a = s.g["accessors"][i]; bv = s.g["bufferViews"][a["bufferView"]]; t = CT[a["componentType"]]; c = NC[a["type"]]
        o = bv.get("byteOffset", 0) + a.get("byteOffset", 0); st = bv.get("byteStride", 0); w = np.dtype(t).itemsize * c
        if st and st != w:
            r = np.lib.stride_tricks.as_strided(s.b[o:], (a["count"], w), (st, 1)); r = np.ascontiguousarray(r).view(t)
        else: r = np.frombuffer(s.b[o:o + a["count"] * w], t)
        r = r.reshape(a["count"], c)
        if a.get("normalized"): r = r.astype(np.float32) / np.iinfo(t).max
        return r

def lin(c): c = np.asarray(c, np.float32); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)

def local(n):
    if "matrix" in n: return np.array(n["matrix"], float).reshape(4, 4).T
    M = np.eye(4); x, y, z, w = n.get("rotation", (0, 0, 0, 1)); s = n.get("scale", (1, 1, 1))
    R = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    M[:3, :3] = R * np.array(s); M[:3, 3] = n.get("translation", (0, 0, 0)); return M

def main(m):
    t0 = time.time(); G = Glb(glb_path(m)); g = G.g; D = os.path.dirname(glb_path(m))
    ov = site_data()["maps"]["de_" + m]["ov"]; mats = g["materials"]
    lo = hi = None
    for f in ("radar", "lower"):
        p = f"{SITE}/assets/{m}-{f}.png"
        if os.path.exists(p):
            a = cv2.imread(p, cv2.IMREAD_UNCHANGED)[..., 3] > 128
            a = cv2.morphologyEx(a.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5)))
            jj, ii = np.nonzero(a); q = np.array([[ii.min(), jj.min()], [ii.max(), jj.max()]])
            l = np.array([ov["x"] + q[0, 0] * ov["s"], ov["y"] - q[1, 1] * ov["s"]]); h = np.array([ov["x"] + q[1, 0] * ov["s"], ov["y"] - q[0, 1] * ov["s"]])
            lo = l if lo is None else np.minimum(lo, l); hi = h if hi is None else np.maximum(hi, h)
    lo -= 250; hi += 250
    info = []
    for a in mats:
        v = a.get("extras", {}).get("vmat", {}); ip = v.get("IntParams", {}); sh = v.get("ShaderName", ""); p = a.get("pbrMetallicRoughness", {})
        nm = a.get("name", ""); ovl = ip.get("F_OVERLAY") == 1 or bool(re.search("overlay|decal", nm, re.I)) or bool(re.search("static_overlay|projected_decal", sh))
        blend = a.get("alphaMode") == "BLEND" or ip.get("F_TRANSLUCENT") == 1
        kind = "skip" if SKIP.search(nm) or re.search("sky|tools|effects", sh) else "water" if re.search("water|liquid", sh) else "overlay" if ovl else "glass" if "glass" in sh and blend else "blend" if blend else "foliage" if "foliage" in sh else "mask" if a.get("alphaMode") == "MASK" else "solid"
        f = np.array(p.get("baseColorFactor", [1, 1, 1, 1])[:3], np.float32)
        if f.max() < .002: f[:] = 1
        t = p.get("baseColorTexture", {}).get("index"); img = g["images"][g["textures"][t]["source"]]["uri"] if t is not None else None
        info.append(dict(name=nm, shader=sh, kind=kind, f=f.tolist(), img=img))
    # small averaged copies of every colour texture, premultiplied by alpha
    need = sorted({i["img"] for i in info if i["img"] and i["kind"] not in ("skip",)}); cache = f"{WORK}/tex_{m}.npz"
    if os.path.exists(cache): z = np.load(cache); T = {k: z["t"][i] for i, k in enumerate(z["k"].tolist())}
    else:
        def rd(u):
            a = cv2.imread(f"{D}/{u}", cv2.IMREAD_UNCHANGED)
            if a is None: return np.full((TEX, TEX, 4), 128, np.uint8)
            if a.dtype == np.uint16: a = (a >> 8).astype(np.uint8)
            if a.ndim == 2: a = a[..., None].repeat(3, 2)
            if a.shape[2] == 3: a = np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
            return cv2.cvtColor(cv2.resize(a, (TEX, TEX), interpolation=cv2.INTER_AREA), cv2.COLOR_BGRA2RGBA)
        with ThreadPoolExecutor(6) as ex: T = dict(zip(need, ex.map(rd, need)))
        np.savez(cache, k=np.array(need), t=np.stack([T[k] for k in need]))
    for i in info: i["alpha"] = float(T[i["img"]][..., 3].mean() / 255) if i["img"] in T else 1.
    print(m, "textures", len(need), f"{time.time()-t0:.0f}s", flush=True)
    W = [None] * len(g["nodes"]); par = {}
    for i, n in enumerate(g["nodes"]):
        for c in n.get("children", []): par[c] = i
    def world(i):
        if W[i] is None: L = local(g["nodes"][i]); W[i] = world(par[i]) @ L if i in par else L
        return W[i]
    PP, CC, MM, UU = [], [], [], []
    bary = np.array([[1/3, 1/3, 1/3], [.7, .15, .15], [.15, .7, .15], [.15, .15, .7], [.45, .45, .1], [.45, .1, .45], [.1, .45, .45]], np.float32)
    for i, n in enumerate(g["nodes"]):
        if "mesh" not in n: continue
        q = i; bad = False
        while q is not None: bad |= bool(SKIPNODE.match(g["nodes"][q].get("name", ""))); q = par.get(q)
        if bad: continue
        for p in g["meshes"][n["mesh"]]["primitives"]:
            mi = p.get("material")
            if mi is None or info[mi]["kind"] == "skip" or p.get("mode", 4) != 4: continue
            at = p["attributes"]; v = G.acc(at["POSITION"]).astype(np.float64)
            if "skin" in n and "JOINTS_0" in at:
                sk = g["skins"][n["skin"]]; ib = G.acc(sk["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
                J = np.stack([world(j) @ ib[k] for k, j in enumerate(sk["joints"])]); w = G.acc(at["WEIGHTS_0"]); jn = G.acc(at["JOINTS_0"]).astype(int)
                v = np.einsum("vk,vkij,vj->vi", w, J[jn], np.c_[v, np.ones(len(v))])[:, :3]
            else: M = world(i); v = v @ M[:3, :3].T + M[:3, 3]
            v = (v[:, [2, 0, 1]] / K).astype(np.float32)
            if (v[:, :2].max(0) < lo).any() or (v[:, :2].min(0) > hi).any(): continue
            ix = G.acc(p["indices"]).ravel().astype(np.int64) if "indices" in p else np.arange(len(v)); t = ix.reshape(-1, 3); P = v[t]
            if "skin" not in n and np.linalg.det(world(i)[:3, :3]) < 0: P = P[:, ::-1]; t = t[:, ::-1]
            k = (P[..., :2].max(1) > lo).all(1) & (P[..., :2].min(1) < hi).all(1); P = P[k]; t = t[k]
            if not len(P): continue
            I = info[mi]; c = np.ones((len(P), 3), np.float32) * .5; uv = np.zeros((len(P), 3, 2), np.float32)
            if I["img"] in T and "TEXCOORD_0" in at:
                tex = T[I["img"]]; uv = G.acc(at["TEXCOORD_0"])[t].astype(np.float32); uv = np.nan_to_num(uv); uv -= np.floor(uv.min(1, keepdims=True)); s = np.einsum("bk,tkc->tbc", bary, uv)
                x = (np.mod(s, 1) * TEX).astype(int) % TEX; px = tex[x[..., 1], x[..., 0]].astype(np.float32) / 255; a = px[..., 3:] + .02
                c = (lin(px[..., :3]) * a).sum(1) / a.sum(1)
            PP.append(P); UU.append(uv); CC.append((c * np.array(I["f"], np.float32)).astype(np.float16)); MM.append(np.full(len(P), mi, np.int16))
    P = np.concatenate(PP); C = np.concatenate(CC); M = np.concatenate(MM); U = np.concatenate(UU)
    np.savez(f"{WORK}/soup_{m}.npz", P=P, C=C, M=M, U=U); json.dump(info, open(f"{WORK}/mats_{m}.json", "w"))
    ks = np.array([i["kind"] for i in info])[M]; print(m, len(P), dict(zip(*[x.tolist() for x in np.unique(ks, return_counts=True)])), P.min((0, 1)), P.max((0, 1)), f"{time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    for m in sys.argv[1:]: main(m)
