"""Cut the real map along the plan: keeps floors, props and wall shells inside the open area, clipped at the
stepped cut height, builds the synthetic wall mass, drops everything nobody can see, bakes the top-down colour.
Reads work/soup, plan. Writes work/cut_<map>_<level>.npz and tex_<map>_<level>_rgb.npy"""
import pickle, sys, time, json
from scipy.spatial import cKDTree
import cv2, numpy as np, mapbox_earcut as earcut
from scipy import ndimage as ni
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely.geometry import Polygon, Point, box
from shapely.ops import polygonize, unary_union
from shapely import prepare, contains_xy
from embreex import rtcore_scene as rtc
from embreex.mesh_construction import TriangleMesh
import clip, windows
from common import *
from config import cfg
from plan import Grid, polys, pxbox, vector, mass, tidy_open

FINE = 2
PLASTER = (.80, .765, .70)

def scene(tris):
    s = rtc.EmbreeScene(); v = np.ascontiguousarray(tris.reshape(-1, 3).astype(np.float32)); TriangleMesh(s, v, np.arange(len(v), dtype=np.int32).reshape(-1, 3)); return s

def hemi(n, up_min):
    """Even directions over the sky dome above elevation up_min (degrees)."""
    i = np.arange(n) + .5; z0 = np.sin(np.radians(up_min)); z = z0 + (1 - z0) * i / n; ph = i * 2.399963; r = np.sqrt(1 - z * z); return np.c_[r * np.cos(ph), r * np.sin(ph), z].astype(np.float32)

def normals(P):
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); l = np.linalg.norm(n, axis=1); return n / np.maximum(l, 1e-12)[:, None], l / 2

def components(P, tol=.25):
    k = np.round(P.reshape(-1, 3) / tol).astype(np.int64); k -= k.min(0); m = k.max(0) + 1; key = (k[:, 0] * m[1] + k[:, 1]) * m[2] + k[:, 2]
    _, inv = np.unique(key, return_inverse=True); f = inv.reshape(-1, 3); n = inv.max() + 1
    g = coo_matrix((np.ones(len(f) * 2, np.int8), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), (n, n)); nc, l = connected_components(g, False); return nc, l[f[:, 0]]

def segs(gs):
    o = []
    for g in gs:
        for p in polys(g):
            for r in [p.exterior, *p.interiors]: c = np.asarray(r.coords); o.append(np.c_[c[:-1], c[1:]])
    return np.concatenate(o) if o else np.zeros((0, 4))

def even(Q, C, M):
    """Neighbouring triangles of one flat surface share most of their colour, so walls do not look like patchwork."""
    n, a = normals(Q); c = Q.mean(1); d = (c * n).sum(1); k = np.c_[M, np.round(n * 3), np.round(d / 8), np.floor(c[:, :2] / 224), np.floor(c[:, 2] / 56)].astype(np.int64); k = np.ascontiguousarray(k)
    _, g = np.unique(k.view(np.dtype((np.void, k.dtype.itemsize * k.shape[1]))).ravel(), return_inverse=True); w = a + 1e-3; W = np.bincount(g, w); m = np.stack([np.bincount(g, C[:, i] * w) / W for i in range(3)], 1)
    return (.25 * C + .75 * m[g]).astype(np.float32)

def arrange(pl, op, solid, wins=()):
    """Cells of the plan: list of (polygon, kind, height). A window leaves its wall standing only up to the sill."""
    fr = box(*solid.buffer(200).bounds); ls = [fr.boundary, op.boundary, solid.boundary] + [s.boundary.intersection(solid.buffer(1)) for s in pl["steps"][1:]] + [w.boundary.intersection(solid.buffer(1)) for w, _ in wins]
    U = unary_union(ls); U = U.segmentize(96); out = []; prepare(op); prepare(solid)
    st = [None] + [s for s in pl["steps"][1:]]
    for f in polygonize(U):
        if f.area < 1e-3: continue
        q = f.representative_point(); L = 0
        for i, s in enumerate(st):
            if s is not None and s.contains(q): L = i
        h = min([z for w, z in wins if w.contains(q)] + [pl["levels"][L]]); out.append((f, "open" if op.contains(q) else "wall" if solid.contains(q) else "out", h))
    return out

def tidy(cells, small=1800, wins=()):
    """Small or sliver-like pieces of cap take the height of the wall piece they share most edge with."""
    cells = [list(c) for c in cells]; w = [i for i, c in enumerate(cells) if c[1] == "wall"]; done = set()
    for i in sorted(w, key=lambda i: cells[i][0].area):
        f = cells[i][0]
        if f.area > small or any(z == cells[i][2] and w.contains(f.representative_point()) for w, z in wins): continue
        best, ln = None, 1.
        for j in w:
            if j == i or cells[j][2] == cells[i][2] or cells[j][2] in {z for _, z in wins} or not cells[j][0].intersects(f): continue
            L = cells[j][0].intersection(f).length
            if L > ln and cells[j][0].area > f.area: best, ln = j, L
        if best is not None: cells[i][2] = cells[best][2]
    return cells

def fan(poly, z):
    rs = [np.asarray(r.coords)[:-1] for r in [poly.exterior, *poly.interiors]]; v = np.concatenate(rs); t = earcut.triangulate_float64(v, np.cumsum([len(r) for r in rs]).astype(np.uint32)).reshape(-1, 3).astype(int)
    P = np.c_[v, np.full(len(v), z)][t]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])[:, 2]; P[n < 0] = P[n < 0][:, ::-1]; return P[np.abs(n) > 1e-6]

def upright(cells, base, FLz, step=96, only=None, depth=None, top=0.):
    """Vertical faces between cells of different height, each facing its lower side."""
    E = {}; key = lambda p: (round(p[0], 2), round(p[1], 2))
    for i, (f, kind, h) in enumerate(cells):
        for r, ccw in [(f.exterior, f.exterior.is_ccw)] + [(r, not r.is_ccw) for r in f.interiors]:
            c = np.asarray(r.coords); c = c if ccw else c[::-1]          # cell on the left
            for a, b in zip(c[:-1], c[1:]): E[(key(a), key(b))] = i
    T = []
    for (a, b), i in E.items():
        j = E.get((b, a)); f, k, h = cells[i]
        if k != "wall": continue
        _, k2, h2 = cells[j] if j is not None else (None, "out", None)
        if only and k2 not in only: continue
        lo = h2 if k2 == "wall" or (k2 == "out" and h2 is not None) else base((np.array(a) + np.array(b)) / 2) if depth is None else h - depth; h = h - top
        if lo >= h: continue
        L = np.hypot(b[0] - a[0], b[1] - a[1]); n = 1; A, B = np.array(a), np.array(b)
        for q in range(n):
            p0 = A + (B - A) * q / n; p1 = A + (B - A) * (q + 1) / n; zs = [lo, h]
            if k2 == "open" and depth is None: z = float(FLz((p0 + p1) / 2)); zs = [lo, z, h] if lo + 4 < z < h - 4 else zs
            if k2 == "out" and h2 is None: zs = [lo, lo + 40, h] if h - lo > 60 else zs
            for z0, z1 in zip(zs[:-1], zs[1:]):     # wall is left of a->b, so face looks right
                q0, q1, q2, q3 = [*p0, z0], [*p1, z0], [*p1, z1], [*p0, z1]; T += [[q0, q1, q2], [q0, q2, q3]]
    return np.array(T, np.float64).reshape(-1, 3, 3)

def main(m, lv):
    t0 = time.time(); c = cfg(m); pl = pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb")); info = json.load(open(f"{WORK}/mats_{m}.json")); z = np.load(f"{WORK}/soup_{m}.npz")
    P, U, C, M = z["P"], z["U"], z["C"].astype(np.float32), z["M"]; G = Grid(pl["ov"]); op, solid = pl["open"], pl["solid"]; FL = pl["F"]; lev = np.array(pl["levels"])
    kind = np.array([i["kind"] for i in info]); alpha = np.array([i["alpha"] for i in info]); names = [i["name"] for i in info]
    wires = r"wire|cable|rope|antenna|clothes_?line|birds?_|pigeon|" + c.get("drop", r"$^"); plants = r"leaves|leaf|branch|foliage|ivy|vine|grass|weed|frond"
    drop = np.array([bool(re.search(wires, n, re.I) and not re.search("blend|spool|drum", n, re.I) or k != "solid" and re.search(plants, n, re.I)) for n, k in zip(names, kind)])
    solidm = ((kind == "solid") | (kind == "water") | ((kind == "mask") & (alpha > .55)) | ((kind == "blend") & (alpha > .8))) & ~drop
    # fine rasters: cut height and floor
    H = Grid.__new__(Grid); H.x0, H.y0 = G.x0, G.y0; H.n = G.n * CELL // FINE
    def ras(g):
        im = np.zeros((H.n, H.n), np.uint8); f = lambda r: np.round((np.asarray(r.coords) - [H.x0, H.y0]) / FINE * 256 - 128).astype(np.int32)
        for p in polys(g): t = np.zeros_like(im); cv2.fillPoly(t, [f(p.exterior)] + [f(r) for r in p.interiors], 1, shift=8); im |= t
        return im > 0
    lab = np.zeros((H.n, H.n), int)
    for i, s in enumerate(pl["steps"]):
        if s is not None: lab[ras(s)] = i
    WN, WE, _ = windows.places(m, lv); panes = unary_union([q["poly"] for q in WN]).intersection(solid.union(op).buffer(1)) if WN else Polygon(); print("  windows", len(WN), "low stretches", len(WE))
    keep = op.buffer(c.get("margin", 10), join_style=2, mitre_limit=2).union(panes); kr = ras(keep); cutr = np.where(kr, lev[lab] - 1.5, -1e9).astype(np.float64)
    up2 = lambda r: np.repeat(np.repeat(r, CELL // FINE, 0), CELL // FINE, 1); over = pl.get("over")
    if over is not None: cutr = np.minimum(cutr, np.where(kr & ~ras(op), up2(over) - 14, np.where(kr & (up2(over) > up2(FL) + 90), up2(over) - 14, 1e9)))        # stay under the floor above
    fl = np.repeat(np.repeat(FL, CELL // FINE, 0), CELL // FINE, 1); opr = ras(op); inner = ni.binary_erosion(opr, iterations=3)
    at = lambda r, x, y: r[np.clip(((y - H.y0) / FINE).astype(int), 0, H.n - 1), np.clip(((x - H.x0) / FINE).astype(int), 0, H.n - 1)]
    zlo, zhi = c.get("geo", {}).get(lv, (-1e9, 1e9)); cm = lev.max()
    nr = ni.binary_dilation(kr[::8, ::8], iterations=2); cx = P.mean(1); lo3 = P.min(1); hi3 = P.max(1)
    big = (hi3[:, 0] - lo3[:, 0] > 30) | (hi3[:, 1] - lo3[:, 1] > 30)
    bx = (hi3[:, 0] > op.bounds[0] - 12) & (lo3[:, 0] < op.bounds[2] + 12) & (hi3[:, 1] > op.bounds[1] - 12) & (lo3[:, 1] < op.bounds[3] + 12)
    near = bx & (big | at(np.repeat(np.repeat(nr, 8, 0), 8, 1)[:H.n, :H.n], cx[:, 0], cx[:, 1])) & (lo3[:, 2] < cm + 400) & (hi3[:, 2] > FL[pl["R"]].min() - 90) & (hi3[:, 2] > zlo) & (lo3[:, 2] < zhi)
    ovl = near & ((kind == "overlay") | ((kind == "blend") & (alpha <= .8)))[M] & ~drop[M]; k = near & solidm[M]
    OP, OU, OM = P[ovl], U[ovl], M[ovl]; P, U, C, M, cx, lo3, hi3 = P[k], U[k], C[k], M[k], cx[k], lo3[k], hi3[k]
    print(m, lv, "near", len(P), f"{time.time()-t0:.0f}s", flush=True)
    # whole props: stand on the floor, well inside, and only a little taller than the cut
    nc, co = components(P); o = np.argsort(co, kind="stable"); cs = np.searchsorted(co[o], np.arange(nc)); mn = np.minimum.reduceat(lo3[o], cs); mx = np.maximum.reduceat(hi3[o], cs)
    ins = np.add.reduceat(at(inner, cx[o, 0], cx[o, 1]).astype(float), cs) / np.diff(np.r_[cs, len(o)]); mid = (mn + mx) / 2
    f = at(fl, mid[:, 0], mid[:, 1]); cu = at(np.where(kr, lev[lab], -1e9), mid[:, 0], mid[:, 1]); sz = mx - mn
    prop = ((ins > c.get("inside", .75)) | (ins > .3) & (sz[:, :2].min(1) > 28) & (sz[:, :2].max(1) < 200) & (mx[:, 2] < f + 200)) & (mn[:, 2] < f + 40) & (mx[:, 2] > cu) & (mx[:, 2] < cu + c.get("tall", 70)) & (mx[:, 2] < f + 72 + 160) & (np.maximum(sz[:, 0], sz[:, 1]) < c.get("propsize", 420)) & (mn[:, 2] > f - 60)
    gap = np.minimum.reduceat((lo3[:, 2] - at(fl, cx[:, 0], cx[:, 1]))[o], cs); junk = (gap > 64) | (sz.max(1) < 5)
    whole = prop[co]
    for q in c.get("whole", {}).get(lv, []): b = pxbox(pl["ov"], [q]).bounds; whole |= ((mid[:, 0] > b[0]) & (mid[:, 0] < b[2]) & (mid[:, 1] > b[1]) & (mid[:, 1] < b[3]) & (sz.max(1) < 760) & (mx[:, 2] < f + 260))[co]
    k = ~junk[co] | whole; P, U, C, M, whole = P[k], U[k], C[k], M[k], whole[k]
    sg = np.concatenate([segs([keep]), segs([s.intersection(keep.buffer(40)) for s in pl["steps"][1:]])]).astype(np.float64); nb = int(np.ceil(G.n * CELL / 64)); st, ix = clip.bucket(sg, G.x0, G.y0, nb, 64.)
    Q, src, n = clip.run(P, U, whole, sg, st, ix, G.x0, G.y0, nb, 64., cutr, float(FINE), cm, len(P) * 3 + 400000)
    assert n >= 0; QU = Q[:, :, 3:]; Q = Q[:, :, :3]; QC, QM, QW = C[src], M[src], whole[src]; e1, e2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; ua = np.minimum(np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) * 2, 1)[src]
    QC = np.c_[QC, ua]
    Q[(kind == "water")[QM], :, 2] += 3; nn, ar = normals(Q); k = ar > .01; cz = Q.mean(1)     # water a touch higher, so the ground never shows through
    # ceilings, lintels and anything hanging: level faces well above the local floor
    ff = at(fl, cz[:, 0], cz[:, 1])
    if pl.get("two") and lv == "upper": k &= Q[:, :, 2].max(1) > pl["ov"]["low"] - 40
    for q in WN: k &= ~(contains_xy(q["poly"].difference(op.buffer(c.get("margin", 10), join_style=2)), cz[:, 0], cz[:, 1]) & (Q[:, :, 2].min(1) < q["sill"] - 12))        # only the window itself, not the outside of the wall below it
    k &= ~((np.abs(nn[:, 2]) > .5) & (cz[:, 2] > ff + c.get("ceil", 76)) & ~QW & ((nn[:, 2] < 0) | (cz[:, 2] > ff + 100)))
    Q, QU, QC, QM, QW, nn, cz = [a[k] for a in (Q, QU, QC, QM, QW, nn, cz)]
    nc, co = components(Q); o = np.argsort(co, kind="stable"); cs = np.searchsorted(co[o], np.arange(nc)); mn = np.minimum.reduceat(Q.min(1)[o], cs); mx = np.maximum.reduceat(Q.max(1)[o], cs)
    gap = np.minimum.reduceat((Q[:, :, 2].min(1) - at(fl, cz[:, 0], cz[:, 1]))[o], cs); junk = (gap > 58) | ((mx - mn).max(1) < c.get("debris", 13)); k = ~junk[co] | QW; Q, QU, QC, QM, QW, nn, cz = [a[k] for a in (Q, QU, QC, QM, QW, nn, cz)]
    print("  clipped", len(Q), f"{time.time()-t0:.0f}s", flush=True)
    # open places without any floor: beside a wall they become wall, elsewhere they get a plain floor patch
    ZG = np.full((H.n, H.n), -1e9); IG = np.full((H.n, H.n), -1, np.int32); clip.top(Q.astype(np.float64), ZG, IG, H.x0, H.y0, float(FINE), np.zeros(len(Q)), normals(Q)[0][:, 2] > .2)
    void = opr & (ZG < FL[pl["R"]].min() - 60)
    if pl.get("other") is not None: void &= ~ras(pl["other"].buffer(12))
    void = ni.binary_opening(void, np.ones((5, 5))); patch = []
    for p in polys(vector(ni.gaussian_filter(void.astype(np.float32), 1), .5, H, tol=3, minarea=500, scale=FINE)):
        if p.buffer(8).intersects(op.boundary) and p.area < 60000: op = op.difference(p.buffer(3, join_style=2))
        else: patch.append((p, float(np.median(fl[ras(p)])) - 1.5))
    q0 = op.area; op = tidy_open(op); print("  floorless places: patched", len(patch), "opened area now", int(op.area), "of", int(pl["open"].area)); how = dict(pl["how"]); how["full"] = how["full"].difference(pl["open"].difference(op).buffer(2)) if pl.get("two") else None; solid, holes, _ = mass(op, c=c, **how); pl["holes"] = holes
    kr = ras(op.buffer(14, join_style=2).union(pl["how"]["J"].buffer(8)) if pl.get("two") else op.buffer(14, join_style=2)) | ras(panes); kr &= ras(solid.union(op).buffer(1)); ce = Q.mean(1); k = at(kr, ce[:, 0], ce[:, 1]); Q, QU, QC, QM, QW, nn, cz = [a[k] for a in (Q, QU, QC, QM, QW, nn, cz)]
    solid = solid.buffer(14, join_style=2, mitre_limit=2).buffer(-14, join_style=2, mitre_limit=2).difference(unary_union(holes) if len(holes) else Polygon()).union(solid).buffer(0)      # no cracks in the outline
    wins = windows.neat(windows.carve(WN, solid) + WE, op, solid)
    PT = np.concatenate([fan(p, z) for p, z in patch]) if patch else np.zeros((0, 3, 3))
    # wall mass
    base = c.get("base", {}).get(lv, round(float(FL[pl["R"]].min()) - 56)); FLz = lambda p: FL[G.ij(p[0], p[1])[::-1]]
    bz = (lambda p: float(FLz(p)) - 40) if c.get("float") and lv == "upper" else (lambda p: base)
    decks = []; dz = c.get("deck", 40); lowest = lev.max()
    cap_op = op.buffer(-.8, join_style=2); cells = tidy(arrange(pl, cap_op, solid, wins), wins=wins); cin = tidy(arrange(pl, op.buffer(4, join_style=2, mitre_limit=2), solid, wins), wins=wins)
    if over is not None:
        def under(cs):
            for q in cs:
                r = G.raster(q[0]); r = r if r.any() else None; v = over[r].min() if r is not None else over[G.ij(*q[0].representative_point().coords[0])[::-1]]
                if q[1] == "wall": q[2] = min(q[2], v - 12)
            return cs
        cells, cin = under(cells), under(cin)
    hz = []
    for h in pl["holes"]: hz.append(min([x for f, k, x in cells if k == "wall" and f.distance(h) < 1] or [lev[0]]) - dz)
    def low(cs):        # sides next to a deck stop just under it
        return [[f, k, next((z - 6 for h, z in zip(pl["holes"], hz) if h.contains(f.representative_point())), None) if k == "out" else x] for f, k, x in cs]
    cells, cin = low(cells), low(cin)
    caps = np.concatenate([fan(f, h) for f, k, h in cells if k == "wall"]); decks = np.concatenate([fan(h, z) for h, z in zip(pl["holes"], hz)]) if hz else np.zeros((0, 3, 3))
    inside = upright(cin, bz, FLz, only=("open",), top=1.); inside = np.concatenate([inside, PT]); walls = np.concatenate([upright(cells, bz, FLz, only=("open",), depth=6), upright(cells, bz, FLz, only=("wall", "out"))])
    Q[:, :, 2] = np.maximum(Q[:, :, 2], base + 2)
    # visible from any angle above ten degrees?
    al = np.concatenate([Q, caps, walls, inside, decks]).astype(np.float32); S = scene(al); D = hemi(160, 8); n, ar = normals(al[:len(Q)]); alive = np.zeros(len(Q), bool)
    pts = [np.array(b, np.float32) for b in ([1/3, 1/3, 1/3], [.8, .1, .1], [.1, .8, .1], [.1, .1, .8])]; rng = np.random.default_rng(1)
    for r in range(48):
        i = np.nonzero(~alive)[0]
        if r >= 16: i = i[ar[i] > 1]
        b = pts[r % 4]; d = D[rng.integers(0, len(D), len(i))]; d = np.where((np.einsum("ij,ij->i", d, n[i]) < 0)[:, None] & (n[i][:, 2:] < 0), d * [-1, -1, 1], d).astype(np.float32); fc = np.einsum("ij,ij->i", d, n[i]) > .02
        i = i[fc]; d = d[fc]; og = (al[i] * b[None, :, None]).sum(1) + n[i] * .4
        alive[i[S.run(og.astype(np.float32), d, query="OCCLUDED") < 0]] = True
    Q, QU, QC, QM, QW = [a[alive] for a in (Q, QU, QC, QM, QW)]; print("  visible", len(Q), "caps", len(caps), "walls", len(walls), f"{time.time()-t0:.0f}s", flush=True)
    # top-down colour: owner triangle per texel at twice the final size
    b = op.buffer(14).bounds; side = max(b[2] - b[0], b[3] - b[1]); N = 4096; px = side / N; X0, Y0 = b[0], b[1]
    ZB = np.full((N, N), -1e9); I = np.full((N, N), -1, np.int32); nn, ar = normals(Q); clip.top(Q.astype(np.float64), ZB, I, X0, Y0, px, np.zeros(len(Q)), nn[:, 2] > .2)
    tx = np.load(f"{WORK}/tex_{m}.npz"); tk = {k: i for i, k in enumerate(tx["k"].tolist())}; tid = np.array([tk.get(i["img"], -1) for i in info]); F = np.array([c.get("water", [.24, .36, .35]) if i["kind"] == "water" and not i["img"] else i["f"] for i in info], np.float64); T = tx["t"]
    from load import lin
    lut = lin(np.arange(256) / 255); L0 = []; lb = np.zeros((len(T), 8), np.int64); p = 0
    for i, a in enumerate(T):
        f = np.dstack([lut[a[..., :3]], a[..., 3:] / 255]).astype(np.float32)
        for l in range(8): lb[i, l] = p; L0.append(f.reshape(-1, 4)); p += f.shape[0] ** 2; f = f.reshape(f.shape[0] // 2, 2, f.shape[1] // 2, 2, 4).mean((1, 3)) if f.shape[0] > 1 else f
    L0 = np.concatenate(L0); MC = np.array([(L0[lb[t, 7]][:3] if t >= 0 else np.array([.5] * 3)) for t in tid]) * F; QC = (QC[:, :3] * (1 - QC[:, 3:]) + MC[QM] * QC[:, 3:]).astype(np.float32); QC = even(Q, QC, QM); wt = (tid[QM] < 0) & (kind[QM] == "water"); QC[wt] = (.5 * F)[QM[wt]]; out = np.zeros((N, N, 3)); clip.shade(Q.astype(np.float64), QU.astype(np.float64), QM.astype(np.int64), F, I, ZB, L0, lb, tid, X0, Y0, px, out, False, ZB)
    # hidden backing behind the real wall faces borrows their colour, so hairline gaps never flash white
    nn, ar = normals(Q); v = (np.abs(nn[:, 2]) < .3) & (ar > 20); tr = cKDTree(Q[v].mean(1)); d, i = tr.query(inside.mean(1), k=24, distance_upper_bound=260); g = np.isfinite(d); i = np.where(g, i, 0); w = g * np.minimum(ar[v][i], 3000) / (20 + np.where(g, d, 1)) ** 2
    ic = np.where(w.sum(1, keepdims=True) > 0, (QC[v][i] * w[..., None]).sum(1) / np.maximum(w.sum(1, keepdims=True), 1e-9), np.array([[.3, .27, .23]]))
    on, _ = normals(OP) if len(OP) else (np.zeros((0, 3)), 0)
    if len(OP):
        cap = np.where(ZB > -1e8, ZB + 12, -1e9); OZ = np.full((N, N), -1e9); OI = np.full((N, N), -1, np.int32); ocz = OP[:, :, 2].max(1); f = at(fl, OP.mean(1)[:, 0], OP.mean(1)[:, 1])
        clip.top(OP.astype(np.float64), OZ, OI, X0, Y0, px, np.zeros(len(OP)), (np.abs(on[:, 2]) > .5) & (ocz < f + 60)); clip.shade(OP.astype(np.float64), OU.astype(np.float64), OM.astype(np.int64), F, OI, OZ, L0, lb, tid, X0, Y0, px, out, True, ZB)
    rgb = out.reshape(N // 2, 2, N // 2, 2, 3); w = (ZB > -1e8).reshape(N // 2, 2, N // 2, 2, 1); rgb = (rgb * w).sum((1, 3)) / np.maximum(w.sum((1, 3)), 1); hv = w.any((1, 3))[..., 0]
    np.savez(f"{WORK}/cut_{m}_{lv}.npz", Q=Q, C=QC, W=QW, M=QM, caps=caps.astype(np.float32), decks=decks.astype(np.float32), inside=inside.astype(np.float32), ic=ic.astype(np.float32), walls=walls.astype(np.float32), rgb=rgb.astype(np.float32), have=hv, Z=ZB[::2, ::2].astype(np.float32), Z4=ZB.astype(np.float32), frame=np.array([X0, Y0, side]), base=base)
    pickle.dump(dict(open=op, solid=solid, holes=holes), open(f"{WORK}/final_{m}_{lv}.pkl", "wb")); print("  baked", f"{time.time()-t0:.0f}s", flush=True)
import re
from plan import CELL
if __name__ == "__main__":
    for m in sys.argv[1:]:
        for lv in cfg(m)["z"]: main(m, lv)
