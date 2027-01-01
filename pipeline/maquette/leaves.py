"""Ivy, hanging plants and bushes, and falling water. The game draws leaves as pictures on flat cards, which would need their own
textures here. Instead every spot of leaf on those cards becomes one small folded leaf with the colour the picture has there."""
import re
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from shapely import contains_xy, distance, get_coordinates, points as dots, shortest_line
import paint
from load import normals
PLANTS = r"leaves|leaf|branch|foliage|ivy|vine|grass|weed|frond|claypot_plants|flower_(?!barrel)"
FALLS = r"water_cascade|water_falling|waterfall"

def leafy(info):
    """Materials that are leaves. The game's foliage shader also draws trunks, roots and awnings, which are as solid as anything else."""
    return np.array([i["kind"] == "foliage" and i["alpha"] < .9 or bool(re.search(PLANTS, i["name"], re.I)) and i["kind"] in ("mask", "blend", "foliage") for i in info])

def scatter(z, t, per, rng, most=400):
    """Random points on the soup triangles t, one per `per` square units: triangle index and corner weights."""
    P = z["P"][t]; ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2; n = np.minimum(np.floor(ar / per + rng.random(len(t))), most).astype(int); r = np.repeat(np.arange(len(t)), n); q = rng.random((len(r), 2), np.float32); f = q.sum(1) > 1; q[f] = 1 - q[f]
    return r, np.c_[1 - q.sum(1), q].astype(np.float32), ar

def grow(S, z, t, solid, op, ok, floor, real, tops, scene, dirs, most=11000, size=5., low=12., reach=30., seed=5):
    """t: soup triangles of plants. ok(x, y, z): inside the model and below its cut. real: the whole map's solid things, tops: the cut tops of the walls.
    Returns corners (n, 3, 3), normals and colours of the leaves. What grows lower than `low` is in the picture of the floor already.
    Most plants grow on walls and hang down from them. The model cuts walls low, so what grows on one comes down with its top."""
    rng = np.random.default_rng(seed); none = (np.zeros((0, 3, 3), np.float32),) * 2 + (np.zeros((0, 3), np.float32),)
    if not len(t): return none
    r, W, ar = scatter(z, t, 9., rng); X = np.einsum("nk,nkc->nc", W, z["P"][t][r]); k = contains_xy(op.buffer(60), X[:, 0], X[:, 1]); r, W, X = r[k], W[k], X[k]
    if not len(r): return none
    down = lambda sc, o, most: (lambda q: np.where((q["primID"] >= 0) & (q["tfar"] < most), q["tfar"], np.inf))(sc.run(o.astype(np.float32), np.ascontiguousarray(np.broadcast_to(np.float32([0, 0, -1]), o.shape)), output=1))
    h = X[:, 2] - floor(X[:, 0], X[:, 1]); wall = contains_xy(solid.buffer(-9), X[:, 0], X[:, 1]); near = np.zeros(len(X), bool); i = np.nonzero(~wall)[0]; near[i] = distance(solid, dots(X[i, 0], X[i, 1])) < reach
    stay = ~wall & ok(X[:, 0], X[:, 1], X[:, 2]) & (h > low) & (near | (h < 76))
    i = np.nonzero(wall & (h > low))[0]; up = down(real, X[i] + [0, 0, 1], 60.) - 1; i, up = i[np.isfinite(up)], up[np.isfinite(up)]
    e = get_coordinates(shortest_line(op, dots(X[i, 0], X[i, 1]))).reshape(-1, 2, 2); xy = X[:, :2].copy(); xy[i] = e[:, 0] + (e[:, 1] - e[:, 0]) * .42      # the wall is thinner here too: what grows behind its edge moves up to it
    top = down(tops, np.c_[xy[i], np.full(len(i), 9e4)], 1e9); top = 9e4 - top; k = np.isfinite(top) & (up < 46); i, up, top = i[k], up[k], top[k]
    new = X[:, 2].copy(); new[i] = top + np.maximum(up * .5, 2.5); move = np.zeros(len(X), bool); move[i] = True
    j = np.nonzero(~wall & ~stay & near & (h > 40) & contains_xy(op.buffer(12), X[:, 0], X[:, 1]))[0]; M = z["M"][t][r]
    for mi in np.unique(M[j]) if len(i) and len(j) else []:       # what hangs over the edge follows the plant it belongs to
        a, b = i[M[i] == mi], j[M[j] == mi]
        if len(a): d, n = cKDTree(X[a] * [1, 1, .6]).query(X[b] * [1, 1, .6], distance_upper_bound=42.); q = np.isfinite(d); b, n = b[q], a[n[q]]; new[b] = X[b, 2] + new[n] - X[n, 2]; move[b] = new[b] > X[b, 2] - h[b] + low
    k = stay | move; X = np.c_[xy, new].astype(np.float32); r, W, X = r[k], W[k], X[k]; print("  plants: points in place", int(stay.sum()), "on walls", len(i), "hanging", int(move.sum()) - len(i), flush=True)
    if not len(r): return none
    c = paint.points(S, z, t[r], W, .5 * np.log2(np.maximum(paint.density(z, t[r], ar[r]) * 9, 1e-3))); k = c[:, 3] > .42; r, X, c = r[k], X[k], c[k, :3]; N = normals(z["P"][t])[r].astype(np.float32)
    if not len(r): return none
    while True:     # one leaf for every small cube with leaves in it
        g = np.floor((X - X.min(0)) / size).astype(np.int64); m = g.max(0) + 1; u, first, inv, n = np.unique((g[:, 0] * m[1] + g[:, 1]) * m[2] + g[:, 2], return_index=True, return_inverse=True, return_counts=True); full = rng.random(len(u)) < n * 9 / (.3 * size * size)
        if full.sum() <= most * 1.5 or size > 14: break
        size *= 1.12
    o = X[first][full].astype(np.float32); c = np.stack([np.bincount(inv, c[:, i]) / n for i in range(3)], 1)[full]; n0 = N[first][full]
    # where a leaf can be seen from tells which way it should face
    see = np.zeros((len(o), 3), np.float32); some = np.zeros(len(o), int)
    for d in dirs: v = scene.run(o + d * .6, np.ascontiguousarray(np.broadcast_to(d, o.shape)), query="OCCLUDED") < 0; see += v[:, None] * d; some += v
    k = some > len(dirs) * .08; o, c, n0, see = o[k], c[k], n0[k], see[k]
    # a leaf holds on to a wall, the ground or to leaves that do: loose ones would hover in the air
    hold = np.zeros(len(o), bool); g = np.float32([(x, y, w) for x in (-1, 0, 1) for y in (-1, 0, 1) for w in (-1, 0, 1) if x or y or w]); g /= np.linalg.norm(g, axis=1, keepdims=True)
    for sc in (scene, tops) if tops is not None else (scene,):
        for d in g: q = sc.run(o, np.ascontiguousarray(np.broadcast_to(d, o.shape)), output=1); hold |= (q["primID"] >= 0) & (q["tfar"] < size * 1.2)
    e = cKDTree(o).query_pairs(size * 1.9, output_type="ndarray"); _, part = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(o),) * 2), False); k = np.bincount(part, hold)[part] > 0
    print("  loose leaves dropped", int((~k).sum()), "of", len(k), flush=True); o, c, n0, see = o[k], c[k], n0[k], see[k]
    if len(o) > most: k = np.sort(rng.permutation(len(o))[:most]); o, c, n0, see = o[k], c[k], n0[k], see[k]
    unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6); out = unit(see); n0 = np.where((n0 * out).sum(1, keepdims=True) < 0, -n0, n0); n = unit(out + .7 * n0 + rng.normal(size=o.shape) * .3)
    a = unit(np.float32([[0, 0, -1]]) + rng.normal(size=o.shape) * .55); a = unit(a - n * (a * n).sum(1, keepdims=True)); b = np.cross(n, a); s = size * rng.uniform(1.15, 1.8, (len(o), 1)); o = o + out * 1.2
    tip, tail, left, right = o + a * s * 1.0, o - a * s * .8, o + b * s * .5 - n * s * .16 - a * s * .1, o - b * s * .5 - n * s * .16 - a * s * .1      # folded along the middle
    P = np.stack([np.stack([tail, left, tip], 1), np.stack([tail, tip, right], 1)], 1); f = normals(P.reshape(-1, 3, 3)).reshape(-1, 2, 3); flip = (f * n[:, None]).sum(2) < 0; P = np.where(flip[..., None, None], P[:, :, ::-1], P); f = np.where(flip[..., None], -f, f)
    c = c * rng.uniform(.82, 1.18, (len(o), 1)); print(f"  leaves {len(o)} of {size:.1f} units", flush=True)
    return P.reshape(-1, 3, 3).astype(np.float32), np.repeat(unit(n + out * .8), 6, 0).reshape(-1, 3, 3).astype(np.float32), np.repeat(c, 2, 0).astype(np.float32)

def falls(S, z, info, op, height, longest=12.):
    """Falling water: corners and, per corner, how high it is in its fall (0 at the foot) and how thick the water is there. Also the foot of each fall, for the foam.
    height(x, y): how high the model is cut. A fall in a niche behind the edge of the open floor moves up to it, or the wall would hide it."""
    M = np.asarray(z["M"]); P, K, foot = [], [], []
    for mi in [i for i, q in enumerate(info) if re.search(FALLS, q["name"], re.I)]:
        t = np.nonzero(M == mi)[0]
        if not len(t): continue
        W = np.repeat(np.eye(3, dtype=np.float32)[None], len(t), 0)
        for _ in range(9):
            X = np.einsum("tab,tbc->tac", W, z["P"][t]); L = np.linalg.norm(X[:, [1, 2, 0]] - X, axis=2); go = L.max(1) > longest
            if not go.any(): break
            i = np.nonzero(go)[0]; e = L[i].argmax(1); a, b, c = W[i, e], W[i, (e + 1) % 3], W[i, (e + 2) % 3]; m = (a + b) / 2; W = np.concatenate([W[~go], np.stack([a, m, c], 1), np.stack([m, b, c], 1)]); t = np.r_[t[~go], t[i], t[i]]
        X = np.einsum("tab,tbc->tac", W, z["P"][t]); v = X.reshape(-1, 3); e = get_coordinates(shortest_line(op, dots(v[:, 0], v[:, 1]))).reshape(-1, 2, 2); q = e[:, 1] - e[:, 0]; d = np.linalg.norm(q, axis=1)
        v = np.c_[e[:, 0] + q * np.minimum(1, 2.5 / np.maximum(d, 1e-6))[:, None], v[:, 2]].astype(np.float32); k = ((d < 30) & (v[:, 2] < height(e[:, 0, 0], e[:, 0, 1]))).reshape(-1, 3).all(1); X, W, t = v.reshape(-1, 3, 3)[k], W[k], t[k]
        if not len(t): continue
        r = np.repeat(t, 3); a = paint.points(S, z, r, W.reshape(-1, 3), np.zeros(len(r), np.float32))[:, 3]; a = (a / max(np.percentile(a, 90), .05)).clip(0, 1).reshape(-1, 3); v = X.reshape(-1, 3); base = np.empty(len(v))
        for s in range(0, len(v), 2000): d = ((v[s:s + 2000, None, :2] - v[None, :, :2]) ** 2).sum(2); base[s:s + 2000] = np.where(d < 50 ** 2, v[None, :, 2], 1e9).min(1)
        h = ((v[:, 2] - base) / 90).clip(0, 1); P.append(X); K.append(np.stack([h.reshape(-1, 3), a], 2)); foot.append(v[v[:, 2] < base + 8])
    if not P: return np.zeros((0, 3, 3), np.float32), np.zeros((0, 3, 2), np.float32), np.zeros((0, 3))
    return np.concatenate(P).astype(np.float32), np.concatenate(K).astype(np.float32), np.concatenate(foot)
