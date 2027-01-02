"""The real wall, painted on the flat backing of the cut map. cut.py keeps real faces only close to the edge of the open area; where the
wall stands further back, the backing is what one sees. Each stretch of it gets the colours of what lies behind, looked at straight on.
Reads work/soup, cut, plan. Writes work/facing_<map>_<level>.npz: the picture (linear), the quads with their place in it, and the backing left plain."""
import json, pickle, sys, time
import numpy as np
from scipy.spatial import cKDTree
from common import *
from config import cfg
from shapely import contains_xy
from cut import scene, normals
from plan import Grid
from load import Glb, surfaces
import paint
WIDE, GUT, FRONT, OUTER, DEEP = 2048, 4, 6., 48., 200.

def quads(T):
    """Upright quads of upright() in cut.py, as (ax, ay, bx, by, low, high), and the triangles that are none."""
    a, b = T[:-1], T[1:]; q = np.zeros(len(T), bool); q[:-1] = (a[:, 0] == b[:, 0]).all(1) & (a[:, 2] == b[:, 1]).all(1) & (np.abs(normals(a)[0][:, 2]) < .1); i = 0; at = []
    while i < len(T):
        if q[i]: at.append(i); i += 2
        else: i += 1
    at = np.array(at, int); rest = np.ones(len(T), bool); rest[at] = rest[at + 1] = False; return np.c_[T[at, 0, :2], T[at, 1, :2], T[at, 0, 2], T[at, 2, 2]].astype(float), T[rest]

def plain(q):
    """Two triangles for each quad, as cut.py makes them."""
    p = lambda x, y, z: np.stack([q[:, x], q[:, y], q[:, z]], 1); a, b, c, d = p(0, 1, 4), p(2, 3, 4), p(2, 3, 5), p(0, 1, 5); return np.stack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)], 1).reshape(-1, 3, 3)

def trace(ids, M, clear, sc, N, O, D, far, rounds=6):
    """What a straight look from O along D meets, nearest first: look, soup triangle, corner weights, distance. Stops at the first solid thing; clear materials (glass, cut-outs) let it pass."""
    off = np.zeros(len(O)); go = np.arange(len(O)); out = []
    for _ in range(rounds):
        r = sc.run((O[go] + D[go] * off[go, None]).astype(np.float32), D[go].astype(np.float32), output=True); p = r["primID"]; ok = (p >= 0) & (off[go] + r["tfar"] < far); go, p, t, u, v = go[ok], p[ok], r["tfar"][ok], r["u"][ok], r["v"][ok]
        if not len(go): break
        off[go] += t; f = (N[p] * D[go]).sum(1); see = f < -.3; q = ids[p]; out.append((go[see], q[see], np.stack([1 - u - v, u, v], 1)[see], off[go][see])); on = (f >= 0) | see & clear[M[q]]; off[go] += .05; go = go[on]       # the side of something: no use looking further
    return [np.concatenate(a) for a in zip(*out)] if out else [np.zeros(0, int), np.zeros(0, int), np.zeros((0, 3)), np.zeros(0)]

def shade(S, z, q, w, px):
    """Colour and alpha there, each material read once."""
    out = np.zeros((len(q), 4), np.float32); o = np.argsort(q, kind="stable"); P = np.asarray(z["P"][q[o]], np.float32); ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2; out[o] = paint.points(S, z, q[o], w[o], .5 * np.log2(np.maximum(paint.density(z, q[o], ar) * px * px, 1e-3)))
    pane = np.array(["3layer_parallax" in i["shader"] for i in S.info])[np.asarray(z["M"][q])]; out[pane, :3] = .07 + .2 * np.minimum(out[pane, :3], .9); return out       # window glass with depth: its first picture is only the light behind it

def main(m, lv):
    t0 = time.time(); Z = np.load(f"{WORK}/cut_{m}_{lv}.npz"); pl = pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb")); G = Grid(pl["ov"]); F = np.where(pl["R"], pl["F"], 1e5); info = json.load(open(f"{WORK}/mats_{m}.json")); z = mapped(f"{WORK}/soup_{m}.npz")
    Q = Z["Q"][~Z["wet"]].astype(np.float32); SQ, NQ = scene(Q), normals(Q)[0]
    def stretches(T):
        """One quad for each stretch of wall, from the lowest to the highest of its pieces."""
        q, rest = quads(T.astype(np.float64)); _, first, seg = np.unique(np.round(q[:, :4], 2), axis=0, return_index=True, return_inverse=True); seg = seg.ravel(); o = np.argsort(seg, kind="stable"); at = np.searchsorted(seg[o], np.arange(len(first))); s = q[first].copy(); s[:, 4] = np.minimum.reduceat(q[o, 4], at); s[:, 5] = np.maximum.reduceat(q[o, 5], at); return s[np.hypot(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]) > .3], rest
    def side(s): d = s[:, 2:4] - s[:, :2]; L = np.linalg.norm(d, axis=1); d = d / L[:, None]; return d, L, np.c_[d[:, 1], -d[:, 0]]
    s, rest = stretches(Z["inside"]); d, L, n = side(s)
    # the floor beside each stretch, also in a pool or pit below it: what lies well below that is never seen
    fl = np.full(len(s), 1e5)
    for a in np.linspace(0, 1, 9):
        for r in (8, 24, 48, 96):
            x = s[:, :2] + (s[:, 2:4] - s[:, :2]) * a + n * r; i, j = G.ij(x[:, 0], x[:, 1]); f = F[j, i]
            if r < 96: fl = np.minimum(fl, f)
            k = np.nonzero(f < 1e5)[0]; o = np.c_[x[k], f[k] + 20].astype(np.float32); go = np.arange(len(k)); down = np.float32([0, 0, -1])
            for _ in range(8):
                if not len(go): break
                h_ = SQ.run(o[go], np.tile(down, (len(go), 1)), output=True); ok = (h_["primID"] >= 0) & (o[go, 2] - h_["tfar"] > f[k[go]] - 420); go = go[ok]; z_ = o[go, 2] - h_["tfar"][ok]; up = NQ[h_["primID"][ok], 2] > .5; np.minimum.at(fl, k[go[up]], z_[up]); o[go, 2] = z_ - .1
    low = np.clip(np.where(fl < 1e5, fl - 24, s[:, 4]), s[:, 4], s[:, 5] - 1); under = s[low > s[:, 4] + 1].copy(); under[:, 5] = low[low > s[:, 4] + 1]; s[:, 4] = low
    # the outside of the upper storey, where it looks over the open area below
    wall, outer = Z["walls"], np.zeros(len(s), bool); others = [pickle.load(open(f"{WORK}/final_{m}_{o}.pkl", "rb"))["open"] for o in cfg(m)["z"] if o != lv and lv == "upper"]
    if others:
        w, wr = stretches(wall); _, l_, n_ = side(w); c_ = (w[:, :2] + w[:, 2:4]) / 2; k = (w[:, 5] - w[:, 4] > 12) & np.any([contains_xy(g, *(c_ + n_ * r).T) for g in others for r in (24, 60, 120)], axis=0)
        if k.any(): s = np.concatenate([s, w[k]]); outer = np.r_[outer, np.ones(k.sum(), bool)]; wall = np.concatenate([plain(w[~k]), wr]); print("  ", int(k.sum()), "stretches look over the storey below", flush=True)
    d, L, n = side(s)
    # long stretches in parts that fit the picture; those fully behind real faces stay plain
    parts, out = [], []
    for i in range(len(s)):
        k = int(np.ceil(L[i] / 1000)); e = np.linspace(0, 1, k + 1)
        for a, b in zip(e[:-1], e[1:]): parts.append([*(s[i, :2] + (s[i, 2:4] - s[i, :2]) * a), *(s[i, :2] + (s[i, 2:4] - s[i, :2]) * b), s[i, 4], s[i, 5]]); out.append(outer[i])
    s, outer = np.array(parts), np.array(out); d, L, n = side(s); h = s[:, 5] - s[:, 4]
    def texels(px, which):
        """Centres of the picture points of some quads: quad, column, row, place."""
        nu, nv = np.maximum(1, np.ceil(L[which] / px)).astype(int), np.maximum(1, np.ceil(h[which] / px)).astype(int); c = nu * nv; o = np.repeat(np.arange(len(which)), c); r = np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c); return which[o], r % nu[o], r // nu[o], nu[o], nv[o]
    def place(i, a, b): return np.c_[s[i, :2] + d[i] * (a * L[i])[:, None], s[i, 5] - b * h[i]]        # a along, b down from the top
    i, x, y, nu, nv = texels(8., np.arange(len(s))); p = place(i, (x + .5) / nu, (y + .5) / nv); N3 = np.c_[n, np.zeros(len(n))]; r = SQ.run((p + N3[i] * 16).astype(np.float32), (-N3[i]).astype(np.float32), output=True); hid = (r["primID"] >= 0) & (r["tfar"] < 15.9) & ((NQ[np.maximum(r["primID"], 0)] * N3[i]).sum(1) > .3); cover = np.bincount(i, hid, len(s)) / np.bincount(i, minlength=len(s)); back = s[cover > .995]; keep = np.nonzero(cover <= .995)[0]
    # shelves in the picture, tallest first; the finest grain that fits
    for px in (2.5, 2.75, 3., 3.5, 4., 5., 6.):
        w, e = np.maximum(1, np.ceil(L[keep] / px)).astype(int), np.maximum(1, np.ceil(h[keep] / px)).astype(int); o = np.argsort(-e * 10000 - w); X = np.zeros(len(keep), int); Y = X.copy(); cx, cy, row = 0, 0, 0
        for j in o:
            if cx + w[j] + 2 * GUT > WIDE: cx, cy, row = 0, cy + row, 0
            X[j], Y[j] = cx + GUT, cy + GUT; cx += w[j] + 2 * GUT; row = max(row, e[j] + 2 * GUT)
        if cy + row <= 2048: break
    H = int(np.ceil(max(cy + row, 64) / 64)) * 64; print(" ", m, lv, "backing", len(s), "stretches,", len(keep), "seen, grain", px, "picture", WIDE, "x", H, flush=True)
    # the whole map near the open area
    kind = np.array([a["kind"] for a in info]); M = np.asarray(z["M"]); bx = (s[:, [0, 2]].min() - DEEP, s[:, [1, 3]].min() - DEEP, s[:, [0, 2]].max() + DEEP, s[:, [1, 3]].max() + DEEP); near = np.isin(kind, ("solid", "mask", "blend"))[M]; lay = (kind == "overlay")[M]; lo, hi = s[:, 4].min() - 4, s[:, 5].max() + 4; ids = []
    for a in range(0, len(M), 1 << 20):
        P = np.asarray(z["P"][a:a + (1 << 20)]); mn, mx = P.min(1), P.max(1); ids.append(a + np.nonzero((mx[:, 0] > bx[0]) & (mn[:, 0] < bx[2]) & (mx[:, 1] > bx[1]) & (mn[:, 1] < bx[3]) & (mx[:, 2] > lo) & (mn[:, 2] < hi) & (near | lay)[a:a + (1 << 20)])[0])
    ids = np.concatenate(ids); I1, I2 = ids[near[ids]], ids[lay[ids]]; P1 = np.asarray(z["P"][I1], np.float32); S1, N1 = scene(P1), normals(P1)[0]; del P1; gl = Glb(glb_path(m)).g["materials"]; S = surfaces(m, info, {"materials": gl})
    if len(I2): P2 = np.asarray(z["P"][I2], np.float32); S2, N2 = scene(P2), normals(P2)[0]; mode = np.array([int(a.get("extras", {}).get("vmat", {}).get("IntParams", {}).get("F_BLEND_MODE", 1)) if "overlay" in b["shader"] else 1 for a, b in zip(gl, info)])
    i, x, y, nu, nv = texels(px, keep); n_ = len(i); K = 4 if n_ < 1.4e6 else 2; c = np.zeros((n_ * K, 3), np.float32); left = np.ones(n_ * K, np.float32); dist = np.full(n_ * K, 1e9)
    O = np.concatenate([place(i, (x + a) / nu, (y + b) / nv) + N3[i] * np.where(outer[i], OUTER, FRONT)[:, None] for a, b in ((.25, .25), (.75, .75), (.25, .75), (.75, .25))[:K]]); D = np.tile(-N3[i], (K, 1)); clear = np.isin(kind, ("mask", "blend"))       # a few looks for each picture point
    g, q, w, t = trace(I1, M, clear, S1, N1, O, D, DEEP); print("   traced", len(g), f"{time.time()-t0:.0f}s", flush=True); k4 = shade(S, z, q, w, px / 2); o = np.lexsort((t, g)); g, t, k4 = g[o], t[o], k4[o]; nth = np.arange(len(g)) - np.maximum.accumulate(np.where(np.r_[True, g[1:] != g[:-1]], np.arange(len(g)), 0))
    for r in range(int(nth.max()) + 1 if len(nth) else 0): f = nth == r; j = g[f]; a = np.where(k4[f, 3] > .85, 1, k4[f, 3]) * left[j]; c[j] += k4[f, :3] * a[:, None]; left[j] -= a; h_ = (dist[j] > 1e8) & (k4[f, 3] > .3); dist[j[h_]] = t[f][h_]
    al = 1 - left; ok = al > .6; c[ok] /= al[ok][:, None]
    if len(I2):       # signs, stains and paint on that wall
        r = S2.run(O.astype(np.float32), D.astype(np.float32), output=True); f = np.nonzero(ok & (r["primID"] >= 0) & (np.abs(r["tfar"] - dist) < 5))[0]
        if len(f): g = I2[r["primID"][f]]; u, v = r["u"][f], r["v"][f]; q_ = c[f]; paint.over(q_, shade(S, z, g, np.stack([1 - u - v, u, v], 1), px / 2), mode[M[g]], np.ones(len(g), bool)); c[f] = q_
    ok = ok.reshape(K, n_); col = (c.reshape(K, n_, 3) * ok[..., None]).sum(0); wt = ok.sum(0)
    ok = wt > 0; col[ok] /= wt[ok][:, None]; p = place(i, (x + .5) / nu, (y + .5) / nv)
    if (~ok).any() and ok.any(): w = np.array([1, 1, 2.]); _, j = cKDTree((p * w)[ok]).query((p * w)[~ok], workers=3); col[~ok] = col[ok][j]        # nothing there: as the wall beside it
    bare = np.zeros(len(s), bool); bare[keep] = True; bare &= outer & (np.bincount(i, ok, len(s)) < .6 * np.maximum(np.bincount(i, minlength=len(s)), 1)); yes = ~bare[keep]        # an outside with hardly any real wall stays plain
    img = np.zeros((H, WIDE, 3), np.float32); have = np.zeros((H, WIDE), bool); at = np.full(len(s), -1); at[keep] = np.arange(len(keep)); gx, gy = X[at[i]] + x, Y[at[i]] + y; img[gy, gx] = np.clip(col, 0, 1); have[gy, gx] = True
    from scipy import ndimage as ni
    j = ni.distance_transform_edt(~have, return_distances=False, return_indices=True); img = img[j[0], j[1]]
    uv = np.c_[X / WIDE, Y / H, (X + w_(L[keep], px)) / WIDE, (Y + w_(h[keep], px)) / H]; print("   painted", int(n_), "points,", round(float(ok.mean()), 3), "of them with a real wall,", int(bare.sum()), "outsides left plain", f"{time.time()-t0:.0f}s", flush=True)
    np.savez(f"{WORK}/facing_{m}_{lv}.npz", img=img.astype(np.float16), quad=s[keep][yes], uv=uv[yes], walls=np.concatenate([wall, plain(s[bare])]).astype(np.float32), plain=np.concatenate([plain(under), plain(back), rest]).astype(np.float32))

def w_(a, px): return np.maximum(1, np.ceil(a / px)).astype(int)

if __name__ == "__main__":
    for m in sys.argv[1:]:
        for lv in cfg(m)["z"]: main(m, lv)
