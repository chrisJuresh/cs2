"""What the cut took away still decides the light: tall walls, roofs and ceilings. Writes, for each map,
the missing parts as a shadow caster that is never drawn, and how much sky reaches every spot in the real map.
Reads work/soup, plan, final. Writes models/<map>-light.js. Run after cut.py."""
import json, pickle, re, subprocess, sys, time
import cv2, numpy as np
from PIL import Image
from scipy import ndimage as ni
import clip
from common import *
from config import cfg
from plan import CELL, Grid, polys
from cut import FINE, components, hemi, lifted, normals, scene
from passes import through

SKY = 512                                    # pixels of the sky map along its longer side
PLANTS = r"leaves|leaf|branch|foliage|ivy|vine|grass|weed|frond"

def fine(G):
    H = Grid.__new__(Grid); H.x0, H.y0 = G.x0, G.y0; H.n = G.n * CELL // FINE
    def ras(g):
        im = np.zeros((H.n, H.n), np.uint8); f = lambda r: np.round((np.asarray(r.coords) - [H.x0, H.y0]) / FINE * 256 - 128).astype(np.int32)
        for p in polys(g): t = np.zeros_like(im); cv2.fillPoly(t, [f(p.exterior)] + [f(r) for r in p.interiors], 1, shift=8); im |= t
        return im > 0
    return H, ras

def above(P, cut, H):
    """The part of every triangle above a raster of heights. clip.run keeps what is below, so the map is turned over."""
    N = P * np.array([1, 1, -1], np.float32); nb = int(np.ceil(H.n * FINE / 64)); st, ix = clip.bucket(np.zeros((0, 4)), H.x0, H.y0, nb, 64.)
    Q, src, n = clip.run(N, np.zeros((len(P), 3, 2), np.float32), np.zeros(len(P), bool), np.zeros((1, 4)), st, ix, H.x0, H.y0, nb, 64., -cut, float(FINE), 0., len(P) * 2 + 1000); assert n >= 0
    return Q[:, :, :3] * np.array([1, 1, -1], np.float32)

def split(P, size=160):
    """Cuts long triangles, so that one triangle does not span places with different cut heights."""
    for _ in range(7):
        e = np.linalg.norm(P - np.roll(P, -1, 1), axis=2); k = e.argmax(1); go = e.max(1) > size
        if not go.any(): break
        r = P[go]; i = np.arange(len(r)); k = k[go]; a, b, c = r[i, k], r[i, (k + 1) % 3], r[i, (k + 2) % 3]; m = (a + b) / 2; P = np.concatenate([P[~go], np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    return P

def suns(m=None):
    """Every way the sun can stand or pass over a map on its way between the two sides (DAY in looks.js), with some room around both ends; 0 is south, 90 east. Without a map: from anywhere, for lighting.html."""
    if m: d = [(a + i, max(h + j, 8)) for a, h in day(m).values() for i in (-18, -9, 0, 9) for j in (-10, -5, 0, 5)] + day(m, 17)
    else: d = [(a + e * 7 % 15, e) for e in (9, 14, 20, 27, 35, 44, 54, 65, 78) for a in range(-180, 180, 15)]
    a, e = np.radians(np.array(d)).T; return np.c_[np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)].astype(np.float32)

def main(m, around=False):
    t0 = time.time(); c = cfg(m); lvs = list(c["z"]); info = json.load(open(f"{WORK}/mats_{m}.json")); z = mapped(f"{WORK}/soup_{m}.npz"); P, M = z["P"], z["M"]
    T = through(info, c.get("drop", "$^")); plant = np.array([i["kind"] != "solid" and bool(re.search(PLANTS, i["name"], re.I)) for i in info])
    ok = (T >= 0) & (T < .45) & ~plant; P = P[ok[M]]; del M, z
    L = {lv: pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb")) for lv in lvs}; E = {lv: pickle.load(open(f"{WORK}/final_{m}_{lv}.pkl", "rb")) for lv in lvs}; G = Grid(L[lvs[0]]["ov"]); H, ras = fine(G)
    up2 = lambda r: np.repeat(np.repeat(r, CELL // FINE, 0), CELL // FINE, 1); at = lambda r, x, y: r[np.clip(((y - H.y0) / FINE).astype(int), 0, H.n - 1), np.clip(((x - H.x0) / FINE).astype(int), 0, H.n - 1)]
    low = min(float(L[lv]["F"][L[lv]["R"]].min()) for lv in lvs); P = P[P[:, :, 2].max(1) > low]; n, ar = normals(P); P = P[ar > 1.5]; print(m, "triangles", len(P), f"{time.time()-t0:.0f}s", flush=True)
    cut, floor, solid, opened = {}, {}, {}, {}
    for lv in lvs:
        pl = L[lv]; lab = np.zeros((H.n, H.n), int)
        for i, s in enumerate(pl["steps"]):
            if s is not None: lab[ras(s)] = i
        cut[lv] = np.maximum(np.array(pl["levels"], np.float64)[lab], up2(lifted(pl, G))); floor[lv] = up2(pl["F"]).astype(np.float64); opened[lv] = ras(E[lv]["open"]); solid[lv] = ras(E[lv]["solid"]) | opened[lv]   # a ramp between two storeys is open floor outside the outline of the walls
        if pl.get("over") is not None: cut[lv] = np.minimum(cut[lv], up2(pl["over"]) - 14)
    S = scene(P); n, _ = normals(P); flat = np.abs(n[:, 2]) > .5
    def missing(lv, where, top=None):
        """What was cut off over one storey: everything above the cut, and ceilings that hung below it."""
        k = np.where(where, cut[lv] + 1, 1e9); Q = split(P[P[:, :, 2].max(1) > cut[lv].min()]); Q = above(Q, k, H); F = split(P[flat & (P[:, :, 2].min(1) > floor[lv].min() + 70)], 64); ce = F.mean(1); fn = normals(F)[0]; f = at(floor[lv], ce[:, 0], ce[:, 1])
        h = at(opened[lv] & where, ce[:, 0], ce[:, 1]) & (F[:, :, 2].max(1) <= at(cut[lv], ce[:, 0], ce[:, 1]) + 1) & (ce[:, 2] > f + c.get("ceil", 76)) & ((fn[:, 2] < 0) | (ce[:, 2] > f + 100)); Q = np.concatenate([Q, F[h]])
        if top is not None: ce = Q.mean(1); Q = Q[ce[:, 2] < at(top, ce[:, 0], ce[:, 1])]
        return Q
    every = np.ones((H.n, H.n), bool)
    if len(lvs) == 1: parts = {"all": missing(lvs[0], every)}
    else:       # over the upper storey its own cut counts; what it hides from the lower one only matters once it is lifted off
        up = solid["upper"]; parts = {"all": np.concatenate([missing("upper", up), missing("lower", ~up)]), "lifted": missing("lower", up & solid["lower"], cut["upper"])}
    # keep what stands between the sun and the play area, and its surroundings
    D = suns(None if around else m); O = []
    for lv in lvs:
        jj, ii = np.nonzero(opened[lv][::16, ::16]); x = H.x0 + (ii * 16 + .5) * FINE; y = H.y0 + (jj * 16 + .5) * FINE; f = at(floor[lv], x, y); O += [np.c_[x, y, f + h] for h in (4, 60)]
    O = np.concatenate(O).astype(np.float32); out = []
    for nm, Q in parts.items():
        nc, co = components(Q); o = np.argsort(co, kind="stable"); cs = np.searchsorted(co[o], np.arange(nc)); mn = np.minimum.reduceat(Q.min(1)[o], cs); mx = np.maximum.reduceat(Q.max(1)[o], cs); Q = Q[((mx - mn).max(1) > 40)[co]]
        SQ = scene(Q); hit = np.zeros(len(Q), bool)
        for d in D[::2]: r = SQ.run(O, np.ascontiguousarray(np.broadcast_to(d, O.shape))); hit[r[r >= 0]] = True
        v = np.floor(Q.mean(1) / 64).astype(np.int64); v -= v.min(0); w = v.max(0) + 1; key = (v[:, 0] * w[1] + v[:, 1]) * w[2] + v[:, 2]; K = Q[np.isin(key, np.unique(key[hit]))]; print("  ", nm, "missing", len(Q), "in the way", len(K), f"{time.time()-t0:.0f}s", flush=True)
        u, inv = np.unique(np.round(K.reshape(-1, 3) * 2).astype(np.int32), axis=0, return_inverse=True); I = inv.reshape(-1, 3); I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]; f = f"{WORK}/{'suns' if around else 'light'}_{m}_{nm}"; (u / 2).astype(np.float32).tofile(f + ".v"); I.astype(np.uint32).tofile(f + ".i"); out.append(dict(name=nm, file=f))
    if around:
        f = f"{WORK}/suns_{m}.json"; json.dump(dict(map=m, parts=out, bag="MAQUETTE_SUNS", target=c.get("shade", 36000) * 2), open(f, "w")); subprocess.run(["node", f"{HERE}/light.mjs", f, f"{SITE}/models/{m}-suns.js"], check=True); print(m, "done", f"{time.time()-t0:.0f}s", flush=True); return
    # share of the sky a player sees from every spot, in the whole map: 1..200 inside, 255 where the model ends
    dirs = hemi(110, 4); side = H.n * FINE; px = side / SKY; sky = {}
    for lv in lvs:
        x, y = np.meshgrid(H.x0 + (np.arange(SKY) + .5) * px, H.y0 + (np.arange(SKY) + .5) * px); near = ni.binary_dilation(opened[lv], iterations=3); k = at(near, x, y); xx, yy = x[k], y[k]; f = at(floor[lv], xx, yy); best = np.zeros(len(xx))
        for h in (36, 72):
            o = np.c_[xx, yy, f + h].astype(np.float32); s = np.zeros(len(xx)); w = 0
            for d in dirs: s += d[2] * (S.run(o, np.ascontiguousarray(np.broadcast_to(d, o.shape)), query="OCCLUDED") < 0); w += d[2]
            best = np.maximum(best, s / w)
        v = np.zeros((SKY, SKY), np.float32); v[k] = best; w = cv2.GaussianBlur(k.astype(np.float32), (0, 0), 1.1); v = np.where(k, cv2.GaussianBlur(v, (0, 0), 1.1) / np.maximum(w, 1e-3), 0); i = ni.distance_transform_edt(~k, return_distances=False, return_indices=True); v = v[i[0], i[1]]
        inside = at(solid[lv], x, y); g = np.where(inside, 1 + 199 * v, 255).round().astype(np.uint8)
        for q in E[lv]["holes"]: g[at(ras(q) & ~opened[lv], x, y)] = 255
        f = f"{WORK}/light_{m}_{lv}.png"; Image.fromarray(g[::-1]).save(f); sky[lv] = f; print("  ", lv, "sky share", np.percentile(best, [5, 25, 50, 75, 95]).round(2).tolist(), f"{time.time()-t0:.0f}s", flush=True)
    json.dump(dict(map=m, parts=out, sky=sky, frame=[H.x0, H.y0, side], target=c.get("shade", 36000)), open(f"{WORK}/light_{m}.json", "w")); subprocess.run(["node", f"{HERE}/light.mjs", f"{WORK}/light_{m}.json", f"{SITE}/models/{m}-light.js"], check=True); print(m, "done", f"{time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    for m in sys.argv[1:]:
        if m != "--every": main(m, "--every" in sys.argv)
