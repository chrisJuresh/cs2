"""Read a map's world.glb and write its drawable triangles near the playable area, in game units,
with texture coordinates and one averaged albedo per triangle, worked out from the full game material (material.py).
Output work/mats_<map>.json and work/soup_<map>.npz: P corners, U and U2 texture coordinates, C colour, M material,
B painted blend weights and V painted colours (bytes, per corner)."""
import json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np
from common import K, WORK, glb_path, site_data, SITE
from material import Surfaces, TEX, lin, small
cv2.setNumThreads(1)
SKIP = re.compile(r"tools?(nodraw|clip|trigger|block|invis|skybox|sky)|^sky|occluder|lightshaft|steam_\d|dust_00\d|retakes_blocker|skylight_tint|glow_001|godray|volumetric|^fog|particle|light_?cone|bombsite_tag", re.I)
SKIPNODE = re.compile(r"^(brush_blocker|retake_)")
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)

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

def grid(k):
    """Centres of k x k equal parts of a triangle, as corner weights."""
    b = [((i + 1/3) / k, (j + 1/3) / k) for i in range(k) for j in range(k - i)] + [((i + 2/3) / k, (j + 2/3) / k) for i in range(k) for j in range(k - 1 - i)]; return np.array([(1 - u - v, u, v) for u, v in b], np.float32)

def normals(P):
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]).astype(np.float32); return n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]

def flat(X, N):
    """World position along the two axes a surface lies in, for materials projected on the world."""
    a = np.abs(N); z = (a[:, 2] >= a[:, 0]) & (a[:, 2] >= a[:, 1]); x = ~z & (a[:, 0] >= a[:, 1]); return np.c_[np.where(x, X[:, 1], X[:, 0]), np.where(z, X[:, 1], X[:, 2])].astype(np.float32) / 64

def describe(a, g):
    """What sort of surface a material of the exported map g is, its tint and its picture."""
    v = a.get("extras", {}).get("vmat", {}); ip = v.get("IntParams", {}); sh = v.get("ShaderName", ""); p = a.get("pbrMetallicRoughness", {})
    nm = a.get("name", ""); ovl = ip.get("F_OVERLAY") == 1 or bool(re.search("overlay|decal", nm, re.I)) or bool(re.search("static_overlay|projected_decal", sh))
    blend = a.get("alphaMode") == "BLEND" or ip.get("F_TRANSLUCENT") == 1
    kind = "skip" if SKIP.search(nm) or re.search("sky|tools|effects", sh) else "water" if "water" in sh else "solid" if "liquid" in sh else "overlay" if ovl else "glass" if "glass" in sh and blend else "blend" if blend else "foliage" if "foliage" in sh else "mask" if a.get("alphaMode") == "MASK" else "solid"
    f = np.array(p.get("baseColorFactor", [1, 1, 1, 1])[:3], np.float32)
    if f.max() < .002: f[:] = 1
    t = p.get("baseColorTexture", {}).get("index"); img = g["images"][g["textures"][t]["source"]]["uri"] if t is not None else None
    return dict(name=nm, shader=sh, kind=kind, f=f.tolist(), img=img)

def surfaces(m, info=None, g=None):
    """The materials of a map, ready to be asked for colours."""
    info = info or json.load(open(f"{WORK}/mats_{m}.json")); g = g or Glb(glb_path(m)).g; z = np.load(f"{WORK}/tex_{m}.npz"); t = z["t"]; s = Surfaces(info, g["materials"], os.path.dirname(glb_path(m))); s.src.update({k: t[i] for i, k in enumerate(z["k"].tolist())}); return s

def colours(S, z, chunk=1 << 18):
    """Averaged colour of every triangle, one material at a time; more samples where a triangle spans much of its texture."""
    P, U, M = z["P"], z["U"], np.asarray(z["M"]); C = np.empty((len(P), 3), np.float16); o = np.argsort(M, kind="stable").astype(np.int32); cut = np.searchsorted(M[o], np.arange(len(S.info) + 1))
    for mi in range(len(S.info)):
        for s in range(cut[mi], cut[mi + 1], chunk // 9):
            t = o[s:min(s + chunk // 9, cut[mi + 1])]; u = U[t]; e, f = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]; ar = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) / 2 * TEX * TEX
            for k, lo, hi in ((3, -1, 9 * 64), (6, 9 * 64, 36 * 64), (12, 36 * 64, 1e30)):
                q = np.nonzero((ar > lo) & (ar <= hi))[0]; b = grid(k); n = len(b)
                for v in range(0, len(q), chunk // n):
                    i = t[q[v:v + chunk // n]]; at = lambda a: np.einsum("bk,tkc->tbc", b, a[i].astype(np.float32)).reshape(len(i) * n, -1); N = np.repeat(normals(P[i]), n, 0)
                    c = S.shade(mi, at(U), at(z["U2"]), flat(at(P), N), at(z["B"]) / 255, at(z["V"]) / 255, N, np.repeat(.5 * np.log2(np.maximum(ar[q[v:v + chunk // n]] / n, 1e-3)), n)).reshape(len(i), n, 4); a = c[..., 3:] + .02; C[i] = (c[..., :3] * a).sum(1) / a.sum(1)
        S.forget()
    return C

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
    info = [describe(a, g) for a in mats]
    # small averaged copies of every colour texture, premultiplied by alpha
    need = sorted({i["img"] for i in info if i["img"] and i["kind"] not in ("skip",)}); cache = f"{WORK}/tex_{m}.npz"
    if os.path.exists(cache): z = np.load(cache); t = z["t"]; T = {k: t[i] for i, k in enumerate(z["k"].tolist())}
    else:
        with ThreadPoolExecutor(3) as ex: T = dict(zip(need, ex.map(lambda u: small(f"{D}/{u}"), need)))
        np.savez(cache, k=np.array(need), t=np.stack([T[k] for k in need]))
    for i in info: i["alpha"] = float(T[i["img"]][..., 3].mean() / 255) if i["img"] in T else 1.
    print(m, "textures", len(need), f"{time.time()-t0:.0f}s", flush=True)
    W = [None] * len(g["nodes"]); par = {}
    for i, n in enumerate(g["nodes"]):
        for c in n.get("children", []): par[c] = i
    def world(i):
        if W[i] is None: L = local(g["nodes"][i]); W[i] = world(par[i]) @ L if i in par else L
        return W[i]
    kinds = dict(P=(np.float32, (3, 3)), U=(np.float32, (3, 2)), U2=(np.float32, (3, 2)), B=(np.uint8, (3, 4)), V=(np.uint8, (3, 4)), M=(np.int16, ())); raw = {k: open(f"{WORK}/raw_{m}_{k}", "wb") for k in kinds}       # written out as it is read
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
            uv = lambda k: np.nan_to_num(G.acc(at[k])[t].astype(np.float32)) if k in at else np.zeros((len(P), 3, 2), np.float32); byte = lambda k, d: np.round(np.clip(np.nan_to_num(a), 0, 1) * 255).astype(np.uint8)[t] if k in at and (a := G.acc(at[k]).astype(np.float32) / (255 if g["accessors"][at[k]]["componentType"] == 5121 and not g["accessors"][at[k]].get("normalized") else 1)).shape[1] == 4 else np.full((len(P), 3, 4), d, np.uint8)
            for k, a in dict(P=P, U=uv("TEXCOORD_0"), U2=uv("TEXCOORD_1"), B=byte("_TEXCOORD_4", 0), V=byte("COLOR_0", 255), M=np.full(len(P), mi, np.int16)).items(): raw[k].write(np.ascontiguousarray(a, kinds[k][0]).tobytes())
    for f in raw.values(): f.close()
    z = {k: np.memmap(f"{WORK}/raw_{m}_{k}", t, "r").reshape(-1, *s) for k, (t, s) in kinds.items()}; print(m, "read", len(z["M"]), f"{time.time()-t0:.0f}s", flush=True)
    S = surfaces(m, info, g); print(m, "materials", f"{time.time()-t0:.0f}s", flush=True); z["C"] = colours(S, z); P, M = z["P"], np.asarray(z["M"])
    np.savez(f"{WORK}/soup_{m}.npz", **z); json.dump(info, open(f"{WORK}/mats_{m}.json", "w"))
    ks = np.array([i["kind"] for i in info])[M]; print(m, len(P), dict(zip(*[x.tolist() for x in np.unique(ks, return_counts=True)])), P.min((0, 1)), P.max((0, 1)), f"{time.time()-t0:.0f}s", flush=True)
    del z, P, M, S      # let go of the files before removing them
    for k in kinds: os.remove(f"{WORK}/raw_{m}_{k}")

if __name__ == "__main__":
    for m in sys.argv[1:]: main(m)
