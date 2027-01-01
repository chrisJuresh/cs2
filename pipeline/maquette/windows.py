"""Finds the real windows in the walls around the open area, so that the cut can leave them open instead of filling them with wall.
Level rays go outwards through the full map from just inside every wall; where they get through, at a sill and under a lintel, is a window.
    PY windows.py mirage     lists what it finds"""
import json, pickle, sys
import numpy as np
from scipy import ndimage as ni
from shapely import contains_xy
from shapely.geometry import LineString, Polygon
from embreex import rtcore_scene as rtc
from embreex.mesh_construction import TriangleMesh
from common import *
from config import cfg
from passes import through
from plan import Grid, polys

ALONG, UP, TOP = 3., 4., 200.      # steps along the wall and up it, and how far above the floor to look
IN, FAR = 5., 150.                 # start this far inside, and call it outdoors this far behind the wall
DEEP = 72.                         # no wall is opened further back than this

def blockers(P, M, info, drop="$^"):
    """Everything that stops light: no glass, leaves or cables. Bars stay; find() sees past them."""
    T = through(info, drop)[M]; leaf = np.array([i["kind"] == "foliage" for i in info])[M]; Q = P[(T >= 0) & (T < .1) & ~leaf]
    s = rtc.EmbreeScene(); v = np.ascontiguousarray(Q.reshape(-1, 3).astype(np.float32)); TriangleMesh(s, v, np.arange(len(v), dtype=np.int32).reshape(-1, 3)); return s

def reach(s, o, d):
    r = s.run(np.ascontiguousarray(o, np.float32), np.ascontiguousarray(d, np.float32), output=1); return np.where(r["primID"] >= 0, r["tfar"], 1e9)

def find(op, FL, G, s, cut, cap=260.):
    """op: open area, FL: floor raster on grid G, s: blockers(), cut(x, y): cut height. Returns dicts: poly (the hole in plan), sill, top, width, mid."""
    out = []
    for p in polys(op):
        for r in [p.exterior, *p.interiors]:
            n = int(r.length / ALONG)
            if n < 8: continue
            t = (np.arange(n) + .5) * r.length / n; c = np.array([r.interpolate(x).coords[0] for x in t]); a = np.array([r.interpolate((x + .5) % r.length).coords[0] for x in t]) - c
            a /= np.maximum(np.linalg.norm(a, axis=1), 1e-9)[:, None]; w = np.c_[a[:, 1], -a[:, 0]]; flip = contains_xy(op, *(c + w * 2).T); w[flip] *= -1       # w points into the wall
            i = c - w * IN; f = FL[G.ij(i[:, 0], i[:, 1])[::-1]].astype(float); H = np.arange(6., TOP, UP)
            k = np.arange(IN, 96., 8.); q = c[:, None] - w[:, None] * k[None, :, None]; g = FL[G.ij(q[..., 0].ravel(), q[..., 1].ravel())[::-1]].astype(float).reshape(n, -1); ins = contains_xy(op, q[..., 0].ravel(), q[..., 1].ravel()).reshape(n, -1) & np.isfinite(g) & (g > f[:, None] - 72); f0 = np.where(ins, g, np.inf).min(1); f0 = np.where(np.isfinite(f0), f0, f)     # the floor in front, not a bench under the window
            o = np.c_[np.repeat(i, len(H), 0), (f[:, None] + H).ravel()]; D = reach(s, o, np.c_[np.repeat(w, len(H), 0), np.zeros(len(o))]).reshape(n, -1) - IN
            k = np.arange(8., FAR, 4.); q = c[:, None] + w[:, None] * k[None, :, None]; back = contains_xy(op, q[..., 0].ravel(), q[..., 1].ravel()).reshape(n, -1); room = np.where(back.any(1), k[back.argmax(1)], 1e9)     # the next open place behind this wall
            free = D > np.minimum(FAR, room + 8)[:, None]; free = ni.binary_opening(ni.binary_closing(np.pad(free, 3, mode="edge"), np.ones((5, 3)))[3:-3, 3:-3], np.ones((5, 4))); L, m = ni.label(free)
            for j, sl in enumerate(ni.find_objects(L), 1):
                g = L[sl] == j; x = np.arange(sl[0].start, sl[0].stop); wide = g.sum(0); width = len(x) * r.length / n
                if g.mean() < .5 or width < 18 or width > cap or not np.isfinite(f[x]).all(): continue
                low = H[sl[1]][np.nonzero(wide > .5 * wide.max())[0][0]] - UP / 2; z = np.median(f[x]) + low; e = (len(x) - 1) // 2; mid = c[x[e]]; W = w[x].mean(0); W /= np.linalg.norm(W)
                if z - np.median(f0[x]) < 14 or np.abs(w[x] @ W).min() < .9: continue                          # a doorway or a drop, or round a corner
                hs = reach(s, np.c_[c[x] + w[x] * 10, np.full(len(x), z + 10)], np.tile([0, 0, 1.], (len(x), 1)))
                if (hs < 420).mean() < .6 and not (sl[1].stop < len(H) - 2 and (D[x][:, sl[1].stop + 1:] < 24).any(1).mean() > .6): continue                                            # nothing above: the top of a low wall
                cz = cut(*(mid - W * IN))
                if z > cz - 10: continue                                                       # above the cut
                side = reach(s, np.c_[np.repeat([mid], 40, 0) + W * np.arange(40)[:, None] * 4, np.full(40, min(z + 16, cz))], np.tile([*(c[x[-1]] - c[x[0]]) / max(np.linalg.norm(c[x[-1]] - c[x[0]]), 1e-9), 0], (40, 1)))
                deep = 4. * (np.nonzero(side > width)[0][0] if (side > width).any() else 40)     # where the sides of the hole end
                deep = float(np.clip(deep, 14, DEEP)); deep = min(deep, room[x].min() + 4)
                A, B = c[x[0]] - a[x[0]] * ALONG / 2, c[x[-1]] + a[x[-1]] * ALONG / 2
                out.append(dict(poly=Polygon([A - W * 3, B - W * 3, B + W * deep, A + W * deep]).buffer(0), sill=float(z), low=float(low), top=float(np.median(f[x]) + H[sl[1].stop - 1]), width=float(width), deep=deep, mid=[float(v) for v in mid], out=[float(v) for v in W], cut=float(cz), inner=bool((room[x] < 1e8).mean() > .5)))
    return out

def carve(W, solid, far=140.):
    """The part of the wall mass each window takes away: all the way out of the wall, not only as deep as its sides."""
    from shapely.geometry import Point
    out = []
    for q in W:
        m, w = np.array(q["mid"]), np.array(q["out"]); d = next((k for k in np.arange(6., far, 2.) if not solid.contains(Point(m + w * k))), None); d = q["deep"] if d is None else d + 2
        a, b, c, e = (np.array(v) for v in list(q["poly"].exterior.coords)[:4]); x = q["poly"].minimum_rotated_rectangle; t = np.array([-w[1], w[0]]); s = [(np.array(v) - m) @ t for v in x.exterior.coords]
        out.append((Polygon([m + t * min(s) - w * 3, m + t * max(s) - w * 3, m + t * max(s) + w * d, m + t * min(s) + w * d]), q["sill"] - 6))
    return out

def cutter(pl):
    """The height of the cut at a place, as cut.py steps it."""
    from shapely.geometry import Point
    st = [(s, h) for s, h in zip(pl["steps"][1:], pl["levels"][1:]) if s is not None]
    def at(x, y):
        h = pl["levels"][0]
        for s, v in st:
            if s.contains(Point(x, y)): h = v
        return h
    return at

def places(m, lv, s=None):
    pl = pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb"))
    if s is None: z = np.load(f"{WORK}/soup_{m}.npz"); s = blockers(z["P"], z["M"], json.load(open(f"{WORK}/mats_{m}.json")), cfg(m).get("drop", "$^"))
    return find(pl["open"], pl["F"], Grid(pl["ov"]), s, cutter(pl)), s

if __name__ == "__main__":
    for m in sys.argv[1:]:
        s = None
        for lv in cfg(m)["z"]:
            W, s = places(m, lv, s); print(m, lv, len(W), "windows")
            for q in sorted(W, key=lambda q: q["mid"]): print("   at %5d %5d  faces %+.1f %+.1f  wide %3d  sill %3d over the floor  cut %3d over it  deep %2d %s" % (*q["mid"], *q["out"], q["width"], q["low"], q["cut"] - q["sill"], q["deep"], "to another room" if q["inner"] else ""))
