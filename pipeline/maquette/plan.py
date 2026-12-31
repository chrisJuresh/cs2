"""Plan of one level: open area, floor heights, stepped cut heights and the wall mass, all as clean polygons.
Needs radar pictures and work/tracks_<map>.npz. Output work/plan_<map>_<level>.pkl"""
import os, pickle, sys
import cv2, numpy as np
from scipy import ndimage as ni
from shapely import affinity, make_valid, set_precision
from shapely.geometry import Polygon, box
from shapely.ops import polygonize, unary_union
from skimage.measure import find_contours
from common import *
from config import cfg

CELL = 4

class Grid:
    """Cell (row j, column i) covers x0+i*CELL.., y0+j*CELL.. ; rows go north."""
    def __init__(s, ov):
        n = int(np.ceil(1024 * ov["s"] / CELL)); s.n = n; s.x0 = ov["x"]; s.y0 = ov["y"] - n * CELL
    def ij(s, x, y): return np.clip(((np.asarray(x) - s.x0) // CELL).astype(int), 0, s.n - 1), np.clip(((np.asarray(y) - s.y0) // CELL).astype(int), 0, s.n - 1)
    def raster(s, geom):
        """True where the cell centre is inside."""
        im = np.zeros((s.n, s.n), np.uint8)
        for p in polys(geom):
            t = np.zeros_like(im); f = lambda r: np.round((np.asarray(r.coords) - [s.x0, s.y0]) / CELL * 256 - 128).astype(np.int32)
            cv2.fillPoly(t, [f(p.exterior)] + [f(r) for r in p.interiors], 1, shift=8); im |= t
        return im > 0

def polys(g):
    if g is None or g.is_empty: return []
    return [g] if g.geom_type == "Polygon" else [p for q in getattr(g, "geoms", []) for p in polys(q)]

def clean(mask, small, hole):
    l, n = ni.label(mask); a = np.bincount(l.ravel()); mask = mask & (a[l] >= small)
    l, n = ni.label(~mask); a = np.bincount(l.ravel()); return mask | (a[l] < hole)

def straighten(c, tol, snap=5):
    """Closed contour (N x 2) to a polygon with few, straight, axis-snapped edges."""
    c = np.asarray(c)
    if np.allclose(c[0], c[-1]): c = c[:-1]
    if len(c) < 8: return None
    k = np.argmax(((c - c.mean(0)) ** 2).sum(1)); c = np.roll(c, -k, 0)
    idx = dp(np.vstack([c, c[:1]]), tol)
    if len(idx) < 4: return None
    L = []
    for a, b in zip(idx[:-1], idx[1:]):
        p = np.vstack([c, c[:1]])[a:b + 1]; d = p[-1] - p[0]; ln = np.hypot(*d)
        q = p[len(p) // 8: len(p) - len(p) // 8] if len(p) > 12 else p
        m = q.mean(0); u = d / max(ln, 1e-9)
        if len(q) > 6:
            w = np.linalg.svd(q - m, full_matrices=False)[2][0]; w = w if w @ u > 0 else -w
            if w @ u > .97: u = w
        an = np.degrees(np.arctan2(u[1], u[0])); s = round(an / 90) * 90
        if abs(an - s) < (snap if ln > 60 else 14): u = np.array([np.cos(np.radians(s)), np.sin(np.radians(s))])
        L.append((m, u, ln, p[0], p[-1]))
    out = []; n = len(L)
    for i in range(n):
        (m, u, l1, _, e), (o, v, l2, st, _) = L[i - 1], L[i]; cr = u[0] * v[1] - u[1] * v[0]
        if abs(cr) > .17:
            t = ((o - m)[0] * v[1] - (o - m)[1] * v[0]) / cr; x = m + u * t
            if np.hypot(*(x - st)) < 4 * tol + 6: out.append(x); continue
        # nearly parallel neighbours: keep a step made of both projections
        a = m + u * ((st - m) @ u); b = o + v * ((st - o) @ v)
        out.append(a)
        if np.hypot(*(a - b)) > .5: out.append(b)
    p = Polygon(out)
    return p if p.is_valid else make_valid(p)

def dp(p, tol):
    keep = np.zeros(len(p), bool); keep[[0, -1]] = 1; far = np.argmax(((p - p[0]) ** 2).sum(1)); keep[far] = 1; st = [(0, far), (far, len(p) - 1)]
    while st:
        a, b = st.pop()
        if b <= a + 1: continue
        d = p[b] - p[a]; L = np.hypot(*d); q = p[a + 1:b] - p[a]
        e = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / L if L > 1e-9 else np.hypot(q[:, 0], q[:, 1])
        i = np.argmax(e)
        if e[i] > tol: k = a + 1 + i; keep[k] = 1; st += [(a, k), (k, b)]
    return np.nonzero(keep)[0]

def vector(field, level, G, tol, snap=5, minarea=0, scale=CELL, org=None):
    """Polygons of field > level. field is indexed [row north, column]."""
    f = np.pad(field.astype(np.float32), 2, constant_values=min(0, float(field.min()))); ox, oy = org or (G.x0, G.y0); pos, neg = [], []
    for c in find_contours(f, level):
        xy = np.c_[ox + (c[:, 1] - 2 + .5) * scale, oy + (c[:, 0] - 2 + .5) * scale]
        a = .5 * np.sum(xy[:-1, 0] * xy[1:, 1] - xy[1:, 0] * xy[:-1, 1])
        if abs(a) < minarea: continue
        p = straighten(xy, tol, snap)
        if p is None or p.is_empty: continue
        # sign: find_contours keeps higher values on one side; test instead of trusting it
        i, j = np.clip(((xy[:, 0] - ox) / scale).astype(int), 0, field.shape[1] - 1), None
        (pos if a_inside(field, level, xy, a, ox, oy, scale) else neg).append(p)
    pos.sort(key=lambda p: -p.area); g = unary_union(pos) if pos else Polygon()
    items = sorted([(p.area, 1, p) for p in pos] + [(p.area, 0, p) for p in neg], key=lambda t: -t[0]); g = Polygon()
    for _, s, p in items: g = g.union(p) if s else g.difference(p)
    return g.buffer(0)

def a_inside(field, level, xy, a, ox, oy, scale):
    """Is the inside of this contour the high side? Look a little inwards from a long edge."""
    d = np.roll(xy[:-1], -1, 0) - xy[:-1]; n = np.c_[-d[:, 1], d[:, 0]] * np.sign(a); n /= np.hypot(n[:, 0], n[:, 1])[:, None] + 1e-9
    q = xy[:-1] + n * scale * .8; i = np.clip(((q[:, 0] - ox) / scale).astype(int), 0, field.shape[1] - 1); j = np.clip(((q[:, 1] - oy) / scale).astype(int), 0, field.shape[0] - 1)
    return (field[j, i] > level).mean() > .5

def floors(m, G, c, lv):
    """Topmost walked height per grid cell (nan where nobody walks) from the tracks."""
    z = np.load(f"{WORK}/tracks_{m}.npz"); ijk = z["ijk"].astype(int); n = z["n"].astype(np.float64); zz = ijk[:, 2] * 4.
    lo, hi = c["z"][lv]; k = (zz >= lo) & (zz < hi); ijk, n, zz = ijk[k], n[k], zz[k]
    x = ijk[:, 0] * 8 + 4; y = ijk[:, 1] * 8 + 4; W = G.n // 2; i = ((x - G.x0) // 8).astype(int); j = ((y - G.y0) // 8).astype(int); k = (i > 0) & (i < W - 1) & (j > 0) & (j < W - 1)
    i, j, n, zz = i[k], j[k], n[k], zz[k]; k0 = int(zz.min() // 4) - 1; nz = int(zz.max() // 4) - k0 + 2; kk = (zz // 4).astype(int) - k0
    H = np.zeros((W, W, nz), np.float32); np.add.at(H, (j, i, kk), n)
    H = ni.uniform_filter(H, (3, 3, 1)) * 9; tot = H.sum(2); H2 = H + np.roll(H, 1, 2)      # two bins = 8 units
    ok = (H2 >= np.maximum(4, c.get("topshare", .12) * tot[..., None])) & (H2 >= 1.6 * np.roll(H2, -5, 2)) & (H2 >= np.roll(H2, -1, 2)); has = ok.any(2)
    top = nz - 1 - np.argmax(ok[:, :, ::-1], 2); F = np.where(has, (top + k0) * 4. - 2, np.nan)
    F = np.repeat(np.repeat(F, 2, 0), 2, 1); r = np.full((G.n, G.n), np.nan, np.float32); r[:F.shape[0], :F.shape[1]] = F; return r

def fill(F, mask):
    """Nearest known value everywhere."""
    bad = np.isnan(F) | ~mask; ii = ni.distance_transform_edt(bad, return_distances=False, return_indices=True); return F[ii[0], ii[1]]

def cuts(F, op, H):
    """Quantise the floor into bands whose limits fall where little floor lies; cut = band floor + H."""
    v = F[op]; b0 = int(v.min() // 4) * 4 - 4; h = np.bincount(((v - b0) // 4).astype(int)).astype(float); h = ni.gaussian_filter1d(np.r_[h, np.zeros(4)], .8); N = len(h)
    best = np.full(N + 1, 1e18); best[0] = 0; prev = np.zeros(N + 1, int); cs = np.r_[0, np.cumsum(h)]; z = np.arange(N) * 4.; cz = np.r_[0, np.cumsum(h * z)]; czz = np.r_[0, np.cumsum(h * z * z)]
    for e in range(1, N + 1):
        for s in range(max(0, e - 16), e):        # bands up to 64 units tall
            w = cs[e] - cs[s]; mean = (cz[e] - cz[s]) / w if w > 0 else 0; var = (czz[e] - czz[s]) - w * mean * mean
            co = best[s] + max(var, 0) / 900 + (h[s] * 3 if s else 0) + h.sum() * .012
            if co < best[e]: best[e] = co; prev[e] = s
    ed = []; e = N
    while e > 0: ed.append((prev[e], e)); e = prev[e]
    ed = ed[::-1]; bands = []
    for s, e in ed:
        k = (v >= b0 + s * 4) & (v < b0 + e * 4)
        if k.sum() > 50: bands.append((b0 + s * 4, b0 + e * 4, float(np.median(v[k])), float(np.percentile(v[k], 95))))
    return bands

def absorb(q, R, FL, lev, small):
    """Give small height islands to their neighbour unless that would bury or swallow them."""
    for it in range(4):
        ch = False
        for i in range(len(lev)):
            l, n = ni.label((q == i) & R)
            for k, sl in enumerate(ni.find_objects(l), 1):
                sl = tuple(slice(max(0, t.start - 3), t.stop + 3) for t in sl); me = l[sl] == k; ar = me.sum()
                if ar >= small: continue
                ring = ni.binary_dilation(me, iterations=2) & ~me & R[sl]
                if not ring.any(): continue
                j = np.bincount(q[sl][ring]).argmax(); f = np.percentile(FL[sl][me], 60)
                if lev[i] > lev[j] and ar > small / 2.4 and lev[j] - f < 76: continue
                q[sl][me] = j; ch = True
        if not ch: break
    return q

def pxbox(ov, bs):
    """Boxes given in radar pixels to map coordinates."""
    return unary_union([box(ov["x"] + x0 * ov["s"], ov["y"] - y1 * ov["s"], ov["x"] + x1 * ov["s"], ov["y"] - y0 * ov["s"]) for x0, y0, x1, y1 in bs])

def tidy_open(op, big=5000):
    sq = dict(join_style=2, mitre_limit=3); op = op.buffer(-6, **sq).buffer(6, **sq).buffer(2.5, **sq).buffer(-2.5, **sq).simplify(1.2); return unary_union([p for p in polys(op) if p.area > big])

def area(m, lv, c, ov, G):
    """Open area of one level from its radar picture, checked against the tracks."""
    im = cv2.imread(f"{SITE}/assets/{m}-{'lower' if lv == 'lower' else 'radar'}.png", cv2.IMREAD_UNCHANGED); al = im[..., 3].astype(np.float32) / 255; s = ov["s"]; F0 = floors(m, G, c, lv)
    for b, zmax in c.get("roof", {}).get(lv, []): k = G.raster(pxbox(ov, [b])); F0[k & (F0 > zmax)] = np.nan
    seen = ~np.isnan(F0); a = al.copy()
    if c.get("dark") and lv == "upper":        # some radars draw inner walls as dark lines instead of gaps
        w = (im[..., :3].max(2) < c["dark"]) & ni.binary_erosion(al > .5, iterations=1); w = clean(w, 25, 0); a[ni.binary_dilation(w)] = 0
    yy, xx = np.mgrid[0:1024, 0:1024]; gi, gj = G.ij(ov["x"] + (xx + .5) * s, ov["y"] - (yy + .5) * s); sv = seen[gj, gi]
    for x0, y0, x1, y1 in c.get("seenonly", {}).get(lv, []): t = ni.binary_closing(np.pad(sv, 9), iterations=3)[9:-9, 9:-9]; t = ni.binary_dilation(t, iterations=max(1, round(14 / s))); a[y0:y1, x0:x1] = t[y0:y1, x0:x1]
    a = cv2.GaussianBlur(a, (0, 0), .5); b = a > .5; rec = clean(ni.binary_opening(b, np.ones((3, 3))), 400, int(c.get("hole", 700) / s / s))
    ex = sv & ~ni.binary_dilation(rec, iterations=3); ex = clean(ni.binary_closing(np.pad(ex, 9), iterations=3)[9:-9, 9:-9], 60, 0) & c.get("extra", True)
    rec = clean(rec | (ni.binary_closing(ex | rec, iterations=4) & ni.binary_dilation(ex, iterations=5)), 400, 0)
    f = np.where(rec, np.maximum(a, .51), np.minimum(np.where(ni.binary_dilation(rec), a, 0), .49))
    full = vector(f[::-1], .5, G, tol=c.get("tol", 1.1) * s * .9, minarea=700, scale=s, org=(ov["x"], ov["y"] - 1024 * s)); full = set_precision(full, .05)
    for bs, sgn in c.get("patch", {}).get(lv, []): full = full.union(pxbox(ov, bs)) if sgn > 0 else full.difference(pxbox(ov, bs))
    full = tidy_open(full); op = full
    if lv in c.get("only", {}): op = unary_union([p for p in polys(op.intersection(pxbox(ov, c["only"][lv]))) if p.area > 3000])
    if lv in c.get("cutout", {}): op = unary_union([p for p in polys(op.difference(pxbox(ov, c["cutout"][lv]))) if p.area > 3000])
    return dict(im=im, al=al, full=full, op=op, F0=F0, seen=seen)

def main(m):
    c = cfg(m); ov = site_data()["maps"]["de_" + m]["ov"]; G = Grid(ov); A = {lv: area(m, lv, c, ov, G) for lv in c["z"]}
    if len(A) == 2:
        # the levels are parted by hand (config "only"); where their floors meet, the seam stays open
        u, l = A["upper"], A["lower"]; F = {k: fill(np.where(G.raster(v["op"]), v["F0"], np.nan), G.raster(v["op"])) for k, v in A.items()}
        for p in polys(u["op"].buffer(8).intersection(l["op"].buffer(8))):
            r = G.raster(p.buffer(6)); same = r & (np.abs(F["upper"] - F["lower"]) < c.get("same", 90))
            if same.sum() < 14: continue
            z = vector(ni.gaussian_filter(same.astype(np.float32), 1), .5, G, tol=6, minarea=100).buffer(26); print("  seam", m, [int(v) for v in z.bounds])
            u["J"] = u.get("J", Polygon()).union(l["op"].intersection(z)); l["J"] = l.get("J", Polygon()).union(u["op"].intersection(z))
        for v in A.values(): v.setdefault("J", Polygon())
        u["other"], l["other"] = l["op"], u["op"]
        l["over"] = np.where(G.raster(u["op"].buffer(4)), F["upper"], 1e9); u["low"] = l["op"].buffer(18, join_style=2)
    hull = None
    for lv, a in A.items(): hull = build(m, lv, c, ov, G, a, hull)

def mass(op, full, J, low, above, c):
    """Rims, block between the rooms and sunken decks around an open area."""
    T = c.get("T", 18); rim = op.buffer(T, join_style=2, mitre_limit=1.6); bay = c.get("bay", 75); sq = dict(join_style=2, mitre_limit=2)
    free = full.difference(op) if full is not None and full.area > op.area + 1000 else Polygon()
    if J is not None: free = free.union(J)
    edge = free.buffer(8, join_style=2) if free.area > 0 else free; free = edge.difference(op)
    rim = rim.difference(free); hull = rim.buffer(bay, **sq).buffer(-bay, **sq).union(rim); hull = unary_union([Polygon(p.exterior) for p in polys(hull)]).difference(free)
    if low is not None: hull = hull.difference(low.difference(rim.union(op)))
    if above is not None: hull = hull.intersection(above.buffer(-2, join_style=2)); rim = rim.intersection(hull)     # stays behind the outer wall above
    deck = hull.difference(rim); deck = deck.buffer(-13, **sq).buffer(13, join_style=2, mitre_limit=1.6).intersection(deck).intersection(hull.buffer(-T, join_style=2)); holes = [q for q in polys(deck) if q.area > 3000]
    return hull.difference(unary_union(holes)).difference(edge), holes, hull

def build(m, lv, c, ov, G, a, above=None):
    s = ov["s"]; im, al, op, F0 = a["im"], a["al"], a["op"], a["F0"]; J = a.get("J")
    R = G.raster(op); F1 = fill(np.where(R, F0, np.nan), R)
    # walked height without crates: take the opened surface where the drop looks like a prop
    k = 2 * int(44 / CELL) + 1; X = np.where(R, F1, 1e5).astype(np.float32); el = cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)); mn = cv2.erode(X, el); Y = np.where(R, mn, -1e5).astype(np.float32); O = np.minimum(cv2.dilate(Y, el), F1)
    FL = np.where(F1 - O <= 72, O, F1); FL = fill(np.where(R, FL, np.nan), R); FL = cv2.medianBlur(FL.astype(np.float32), 5); FL = fill(np.where(R, FL, np.nan), R)
    H = c.get("H", 112); bands = cuts(FL, R, H)
    q = np.zeros((G.n, G.n), int); 
    for i, (l, h, med, p95) in enumerate(bands): q[FL >= l] = i
    q = fill(np.where(R, q, np.nan), R).astype(int)
    # tidy band shapes: majority vote, then drop small islands
    for it in range(3):
        sc = np.stack([ni.uniform_filter(((q == i) & R).astype(np.float32), 13) for i in range(len(bands))]); q = np.where(R, sc.argmax(0), q)
    lev = [round(max(med + H, p95 + 84) / 4) * 4. for _, _, med, p95 in bands]
    lev = [min(z, c.get("capmax", {}).get(lv, 1e9)) for z in lev]
    q = absorb(q, R, FL, lev, c.get("minband", 60000) / CELL ** 2)
    q = fill(np.where(R, q, np.nan), R).astype(int)
    for it in range(4): 
        sc = np.stack([ni.uniform_filter((q == i).astype(np.float32), 9) for i in range(len(bands))]); q = sc.argmax(0)
    # nested height steps as polygons
    S = [None]
    for i in range(1, len(bands)): S.append(vector(ni.gaussian_filter((q >= i).astype(np.float32), 1.5), .5, G, tol=14, snap=22, minarea=3000))
    how = dict(full=a["full"], J=J, low=a.get("low") if c.get("float") else None, above=above if lv == "lower" and not c.get("float") else None)
    solid, holes, hull = mass(op, c=c, **how); R = G.raster(op)
    out = dict(ov=ov, x0=G.x0, y0=G.y0, n=G.n, cell=CELL, open=op, solid=solid, holes=holes, how=how, over=a.get("over"), two=J is not None, other=a.get("other"), steps=S, levels=lev, bands=bands, F=FL.astype(np.float32), Fseen=F0, q=q, R=R, H=H)
    pickle.dump(out, open(f"{WORK}/plan_{m}_{lv}.pkl", "wb"))
    big = im[..., :3]; w = al[..., None] * .5; v = cv2.resize((255 * (1 - w) + big * w).astype(np.uint8), None, fx=2, fy=2)
    pt = lambda r: np.round((np.asarray(r.coords) - [ov["x"], ov["y"]]) / [s, -s] * 2 * 8 ).astype(np.int32)
    pal = [(180, 119, 31), (14, 127, 255), (44, 160, 44), (40, 39, 214), (189, 103, 148), (75, 86, 140), (194, 119, 227), (127, 127, 127), (34, 189, 188), (207, 190, 23)]
    t = v.copy()
    qi = cv2.resize(q[::-1].astype(np.uint8), (2048, 2048), interpolation=cv2.INTER_NEAREST); Ri = cv2.resize(G.raster(solid)[::-1].astype(np.uint8), (2048, 2048), interpolation=cv2.INTER_NEAREST) > 0
    for i in range(len(bands)): k = (qi == i) & Ri; t[k] = (t[k] * .5 + np.array(pal[i % 10]) * .5).astype(np.uint8)
    for g, col in ((op, (0, 0, 0)), (solid, (0, 0, 200))):
        for p in polys(g): cv2.polylines(t, [pt(p.exterior)] + [pt(r) for r in p.interiors], True, col, 2, cv2.LINE_AA, 3)
    cv2.imwrite(f"{WORK}/plan_{m}_{lv}.png", t); print(m, lv, "bands", [(int(b[0]), int(b[1]), int(b[2]), int(l)) for b, l in zip(bands, lev)], "open area", int(op.area), "verts", sum(len(p.exterior.coords) + sum(len(r.coords) for r in p.interiors) for p in polys(op)))
    return hull

if __name__ == "__main__":
    for m in sys.argv[1:]: main(m)
