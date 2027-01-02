"""Finds what shines by itself: bulbs, tubes, lit signs, screens and candles, from the glow pictures of the game's own materials, and the
light that shows through pierced lampshades. Stores them as small coloured pieces that the scene draws bright, with the spot of every candle flame and the
walls and floor around each lamp, which its glow follows. Run after light.py, which writes the file.
    PY glow.py mirage"""
import json, os, pickle, re, subprocess, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from shapely import contains_xy, points, prepare, shortest_line, get_coordinates
from common import *
from config import cfg
from cut import lifted, scene, normals, components
from material import fetch, lin, enc
from load import Glb
from bounce import lamps
from plan import Grid
MOST, FAINT = 26000, .035          # triangles a map, and what is too dim to show
FLAME, WARM = re.compile(r"candle_flame", re.I), np.array([1, .56, .17])       # the flames themselves are drawn by the scene; wax shines in this colour
FITTING = re.compile(r"lamp|light|lantern|sconce|bulb|fluor|flour|fixture|chandelier|candle", re.I)

def shining(m, info):
    """Which materials shine, with their glow picture, colour picture, tint and strength."""
    G = Glb(glb_path(m)).g["materials"]; out = {}
    for i, (x, n) in enumerate(zip(G, info)):
        v = (x.get("extras") or {}).get("vmat") or {}; I, F, T, V = (v.get(k, {}) for k in ("IntParams", "FloatParams", "TextureParams", "VectorParams"))
        if n["kind"] in ("skip", "overlay", "water") or I.get("F_SELF_ILLUM") != 1 or FLAME.search(n["name"]): continue
        k = T.get("g_tSelfIllumMask") or next((t for a, t in T.items() if "llum" in a), None)
        if not k or "default_selfillum" in k or re.search(r"decal|_off\b|sky", n["name"], re.I): continue
        out[i] = (k, T.get("g_tColor"), np.array(V.get("g_vSelfIllumTint", [1, 1, 1, 0])[:3], float), F.get("g_flSelfIllumScale", 1.))
    return out, G

def split(P, U, M, edge, most=400000):
    """Halves the longest edge until every piece is small enough to carry the picture in its corners."""
    for _ in range(18):
        L = np.linalg.norm(P[:, [1, 2, 0]] - P, axis=2); g = L.max(1) > edge[M]
        if not g.any() or len(P) > most: break
        i = np.nonzero(g)[0]; e = L[i].argmax(1); a, b, c = ((i, (e + k) % 3) for k in range(3)); pm, um = (P[a] + P[b]) / 2, (U[a] + U[b]) / 2
        P = np.concatenate([P[~g], np.stack([P[a], pm, P[c]], 1), np.stack([pm, P[b], P[c]], 1)]); U = np.concatenate([U[~g], np.stack([U[a], um, U[c]], 1), np.stack([um, U[b], U[c]], 1)]); M = np.concatenate([M[~g], M[i], M[i]])
    return P, U, M

def solid(m, lv, soft):
    """The finished model without its fittings and anything pierced."""
    c = np.load(f"{WORK}/cut_{m}_{lv}.npz"); return scene(np.concatenate([c["Q"][~soft[c["M"]]], c["walls"], c["inside"], *[c[k] for k in ("caps", "decks") if k in c.files and c[k].ndim == 3]]).astype(np.float32))

def flames(P):
    """Each candle flame: the middle of its foot and its height."""
    _, l = components(P); return np.array([[*(p.min(0) + p.max(0))[:2] / 2, p[:, 2].min(), np.ptp(p[:, 2])] for p in (P[l == i].reshape(-1, 3) for i in np.unique(l))])

def around(S, o, R, n=2000):
    """Up to three flat sides (wall, floor, table) within reach of a lamp, the ones most of its light falls on: direction towards the lamp, and distance."""
    i = np.arange(n) + .5; z = 1 - 2 * i / n; a = i * 2.399963; d = np.c_[np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z].astype(np.float32); O = np.ascontiguousarray(np.broadcast_to(np.float32(o), d.shape)); out = []; N = []
    t = np.minimum(S.run(O, d, query="DISTANCE"), 1e4); q = o + d * t[:, None]
    for u in (np.cross(d, [0, 0, 1.]), np.cross(d, [1., 0, 0])):       # the slant of what was hit, from two rays close by
        v = d + .02 * u / np.maximum(np.linalg.norm(u, axis=1), 1e-6)[:, None]; v = np.ascontiguousarray((v / np.linalg.norm(v, axis=1)[:, None]).astype(np.float32)); N.append(o + v * np.minimum(S.run(O, v, query="DISTANCE"), 1e4)[:, None] - q)
    hit = (t < R) & np.isfinite(N[0]).all(1) & np.isfinite(N[1]).all(1); N = np.cross(np.where(hit[:, None], N[0], 0), np.where(hit[:, None], N[1], 0)); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; N *= np.where((N * d).sum(1) > 0, -1, 1)[:, None]; q[~hit] = 0; D = ((o - q) * N).sum(1); left = hit & (D > .5)
    while left.sum() > n * .03 and len(out) < 3:
        k = np.nonzero(left)[0]; j = k[::max(1, len(k) // 80)]; near = np.array([((N[k] @ N[a] > .97) & (np.abs((q[k] - q[a]) @ N[a]) < 2.5)).sum() for a in j])
        if near.max() < n * .03: break
        a = j[near.argmax()]; w = left & (N @ N[a] > .97) & (np.abs((q - q[a]) @ N[a]) < 2.5); v = N[w].mean(0); v /= np.linalg.norm(v); out.append([*v, max(float(np.median((o - q[w]) @ v)), .5)]); left &= ~((N @ v > .9) & (np.abs((o - q) @ v - out[-1][3]) < 4))
    return [x for f in out for x in f]

def seen(p, S, area):
    """Which pieces the finished model leaves in sight: lamps under a floor, in a wall or in the ceiling of the storey below stay out. S: solid(), where fittings never hide their own lamp. area: where players walk; a lamp in a wall must be open to it, not to the back of the wall."""
    o = (p.mean(1) + normals(p)[0] * .6).astype(np.float32); free = np.zeros(len(p), int)
    for e in (30, 45, 60, 75, 89):
        for a in range(0, 360, 45): d = np.float32([np.cos(np.radians(a)) * np.cos(np.radians(e)), np.sin(np.radians(a)) * np.cos(np.radians(e)), np.sin(np.radians(e))]); free += S.run(o, np.ascontiguousarray(np.broadcast_to(d, o.shape)), query="OCCLUDED") < 0
    prepare(area); ok = free >= 4; k = np.nonzero(ok & ~contains_xy(area, o[:, 0], o[:, 1]))[0]
    if len(k):
        t = get_coordinates(shortest_line(points(o[k, 0], o[k, 1]), area)).reshape(-1, 2, 2)[:, 1]; d = t - o[k, :2]; l = np.linalg.norm(d, axis=1); d = np.c_[d / np.maximum(l, 1e-6)[:, None], np.zeros(len(k))].astype(np.float32)
        ok[k] &= S.run(o[k], d, query="DISTANCE") > l + .5
    return ok

def at(t, uv):
    h, w = t.shape[:2]; u, v = uv[..., 0] % 1 * w - .5, uv[..., 1] % 1 * h - .5; i, j = np.floor(u).astype(int), np.floor(v).astype(int); a, b = (u - i)[..., None], (v - j)[..., None]
    g = lambda y, x: t[y % h, x % w].astype(np.float32) / 255; return (g(j, i) * (1 - a) + g(j, i + 1) * a) * (1 - b) + (g(j + 1, i) * (1 - a) + g(j + 1, i + 1) * a) * b

def main(m):
    info = json.load(open(f"{WORK}/mats_{m}.json")); z = mapped(f"{WORK}/soup_{m}.npz"); P, U, M = z["P"], z["U"], z["M"]; L, G = shining(m, info); man = dict(map=m, levels={}); gdir = os.path.dirname(glb_path(m))
    A = lamps(m); hang = np.array([bool(FITTING.search(i["name"])) and i["kind"] in ("solid", "mask", "blend", "glass") and not re.search(r"_off\b|lightpole|trim|streetlight|skylight", i["name"], re.I) for i in info])
    fire = np.array([bool(FLAME.search(i["name"])) for i in info]); hang &= ~fire
    mask = ~fire & np.array([i["kind"] in ("mask", "blend") and .15 < i["alpha"] < .97 for i in info]); cen = P.mean(1)
    for lv in cfg(m)["z"]:
        pl = pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb")); g = Grid(pl["ov"]); near = pl["open"].buffer(10); b = near.bounds        # fittings on and in the walls, not the lit rooms behind sealed windows
        k = np.nonzero((cen[:, 0] > b[0]) & (cen[:, 0] < b[2]) & (cen[:, 1] > b[1]) & (cen[:, 1] < b[3]))[0]; k = k[contains_xy(near, cen[k, 0], cen[k, 1])]
        f = np.nan_to_num(pl["F"][g.ij(cen[k, 0], cen[k, 1])[::-1]].astype(float), nan=-1e9); cut = np.full(len(k), float(pl["levels"][0]))
        for s, h in zip(pl["steps"][1:], pl["levels"][1:]):
            if s is not None: cut[contains_xy(s, cen[k, 0], cen[k, 1])] = h
        cut = np.maximum(cut, lifted(pl, g)[g.ij(cen[k, 0], cen[k, 1])[::-1]])
        k = k[(cen[k, 2] < cut - 1) & (cen[k, 2] > f - 60)]; lit = k[np.isin(M[k], list(L))]
        fl = flames(P[k[fire[M[k]]]]) if fire[M[k]].any() else np.zeros((0, 4)); man.setdefault("flames", {})[lv] = fl.astype(float).round(1).tolist()
        files = {t for i in set(M[lit]) for t in L[i][:2] if t}; dark = k[~np.isin(M[k], list(L))]; shade = np.zeros(0, int); hue = np.zeros((0, 3))
        src, sc = [cen[lit]] if len(lit) else [], [np.full((len(lit), 3), np.nan)] if len(lit) else []        # the lamps a shade can stand around: a shining bulb, or one of the map's lights
        if A is not None: src.append(A["o"]); sc.append(A["c"] / A["c"].max(1, keepdims=True))
        if src:
            src, sc = np.concatenate(src), np.concatenate(sc); d, j = cKDTree(src).query(cen[dark], distance_upper_bound=26); w = np.isfinite(d) & (hang[M[dark]] | mask[M[dark]] & (d < 14)); shade = dark[w]; hue = sc[j[w]]
            files |= {G[i]["extras"]["vmat"]["TextureParams"].get("g_tColor") for i in set(M[shade])} - {None}
        T = fetch(files, gdir) if files else {}; col = {}
        for i in set(M[lit]): n, c, t, s = L[i]; a = T[n][..., :3] / 255. if n in T else np.zeros((4, 4, 3)); w = a.max(2); col[i] = ((lin((T[c][..., :3] / 255.) if c in T else np.ones((1, 1, 3))).reshape(-1, 3) * (w.ravel()[:, None] if c in T and T[c].shape[:2] == w.shape else 1)).sum(0) / (max(w.sum(), 1e-6) if c in T and T[c].shape[:2] == w.shape else 1)) * t
        scale = 1.
        while True:
            e = np.full(len(info), 9.) * scale; e[mask] = 2.2 * scale; o = []
            if len(lit):
                p, u, mm = split(P[lit].astype(np.float32), U[lit], M[lit], e); c = np.zeros((len(p), 3, 3), np.float32)
                for i in set(mm): q = mm == i; n, a, t, s = L[i]; c[q] = (at(T[n], u[q])[..., :3] if n in T else 0) * (lin(at(T[a], u[q])[..., :3]) if a in T else 1) * t * np.clip(s, .3, 3)
                o.append((p, c))
            if len(shade):
                mid = np.nanmean([v for v in col.values()], 0) if col else np.ones(3); h = np.where(np.isnan(hue), mid / max(mid.max(), 1e-6), hue); un, inv = np.unique(np.c_[M[shade], h.round(3)], axis=0, return_inverse=True); inv = inv.ravel()
                p, u, mm = split(P[shade].astype(np.float32), U[shade], inv, e[un[:, 0].astype(int)]); c = np.zeros((len(p), 3, 3), np.float32)
                for i in set(mm):       # through the holes of a pierced shade, or off the pale parts of any other
                    q = mm == i; x = int(un[i, 0]); n = G[x]["extras"]["vmat"]["TextureParams"].get("g_tColor")
                    if n not in T: continue
                    t = at(T[n], u[q]); l = lin(t[..., :3]) @ [.2126, .7152, .0722]; g0 = 1 - t[..., 3] if mask[x] else np.clip((l - .22) / .3, 0, 1); c[q] = g0[..., None] * un[i, 1:]
                o.append((p, c))
            p = np.concatenate([a for a, _ in o]) if o else np.zeros((0, 3, 3), np.float32); c = np.concatenate([a for _, a in o]) if o else p; q = c.max((1, 2)) > FAINT; p, c = p[q], c[q]
            if len(p) <= MOST / len(cfg(m)["z"]): break
            if scale > 4: most = int(MOST / len(cfg(m)["z"])); q = np.sort(np.argsort(-normals(p)[1] * c.max((1, 2)))[:most]); p, c = p[q], c[q]; break       # too many to start with: the ones that shine most
            scale *= 1.3
        if len(fl) and len(p):       # wax lets the light of its flame through: bright at the rim, dark at the foot
            v = p.reshape(-1, 3); d, j = cKDTree(fl[:, :2]).query(v[:, :2], distance_upper_bound=7); w = np.isfinite(d); w[w] &= v[w, 2] < fl[j[w], 2] + 3; w = np.repeat(w.reshape(-1, 3).all(1), 3); f = c.reshape(-1, 3)
            f[w] = (f[w].max(1) * (.06 + .94 * np.exp(-np.maximum(fl[j[w], 2] - v[w, 2], 0) / 4.5)))[:, None] * WARM; c = f.reshape(-1, 3, 3)
        S = solid(m, lv, hang | mask | fire | np.isin(np.arange(len(info)), list(L)))
        if len(p): q = seen(p, S, pl["open"]); hidden = int((~q).sum()); p, c = p[q], c[q]; print("  ", lv, "hidden pieces left out", hidden, "of", len(q), flush=True)
        if len(fl): v = p.reshape(-1, 3); fl = fl[[bool(((np.hypot(*(v[:, :2] - f[:2]).T) < 5) & (np.abs(v[:, 2] - f[2]) < 9)).any()) for f in fl]]; man["flames"][lv] = fl.astype(float).round(1).tolist()       # no flame where its candle is hidden
        if len(p): n = normals(p)[0][:, None]; p = p + n * .25
        halo = []
        if len(p):      # one soft halo for each lamp: pieces that lie close together
            g3 = np.unique(np.round(p.mean(1) / 6).astype(int), axis=0, return_inverse=True); q3 = cKDTree(g3[0] * 6.).query_pairs(15, output_type="ndarray"); _, lab = connected_components(coo_matrix((np.ones(len(q3)), (q3[:, 0], q3[:, 1])), (len(g3[0]),) * 2), False); lab = lab[g3[1].ravel()]; w = normals(p)[1] * c.max((1, 2))
            for i in np.unique(lab):
                q = lab == i; a = p[q].reshape(-1, 3); ext = float((a.max(0) - a.min(0)).max()); W = w[q].sum()
                if ext < 90 and W > 4: halo.append([*(p[q].mean(1) * w[q][:, None]).sum(0) / W, ext / 2 + 16 + min(W, 400) ** .5, *enc(np.clip((c[q].mean(1) * w[q][:, None]).sum(0) / W / max(((c[q].mean(1) * w[q][:, None]).sum(0) / W).max(), 1e-6), 0, 1))]); halo[-1] += around(S, np.array(halo[-1][:3]), halo[-1][3])
        man.setdefault("halo", {})[lv] = [[round(float(x), 2) for x in h] for h in halo]
        v = np.c_[np.round(p.reshape(-1, 3) * 20), np.round(enc(np.clip(c, 0, 1)).reshape(-1, 3) * 40)].astype(np.int64); _, first, inv = np.unique(v, axis=0, return_index=True, return_inverse=True); d = f"{WORK}/glow_{m}_{lv}"
        p.reshape(-1, 3)[first].astype(np.float32).tofile(d + ".v"); (enc(np.clip(c, 0, 1)).reshape(-1, 3)[first] * 255).round().astype(np.uint8).tofile(d + ".c"); inv.astype(np.uint32).tofile(d + ".i"); man["levels"][lv] = d
        print(m, lv, "shining materials", sorted({info[i]["name"].split("/")[-1] for i in set(M[lit])})[:12], "through shades", len(shade), "pieces", len(p), "halos", len(halo), "detail", round(scale, 1), flush=True)
    json.dump(man, open(f"{WORK}/glow_{m}.json", "w")); subprocess.run(["node", f"{HERE}/glow.mjs", f"{WORK}/glow_{m}.json", f"{SITE}/models/{m}-light.js"], check=True)

if __name__ == "__main__":
    for m in sys.argv[1:]: main(m)
