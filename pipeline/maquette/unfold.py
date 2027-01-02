"""A second, flat texture position for every vertex, so that the viewer can keep the light of a whole map in one picture.
   PY unfold.py <map>... [--jobs 2]     writes models/<map>-unfold.js, checks it and draws review/unfold_<map>.png
   PY unfold.py <map>... --mend         only the last step, on finished files: light for thin triangles
   PY unfold.py <map>... --check        only checks the finished files"""
import json, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from heapq import heappop, heappush
import cv2
import numpy as np
from numba import njit
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from common import HERE, MAPS, REVIEW, WORK

SIZE, SUB, STEP, GAP = 4096, 16, 8, 4           # texels across, steps per texel, steps that are used (half texels pack a third smaller), empty texels between charts
TURN, WIDE, TINY = 30., 40., 1.5                # degrees of bend in one chart, its largest size in scene units, smallest width in texels
THIN, LOOSE, JOIN = 1.5, 60., 75.               # triangles thinner than this (texels) may bend more; so may charts of a few texels that join a neighbour
SIDE, DOWN, WET = .8, .35, .5                   # density of walls, undersides and water beside floors

GROUP, GROUPS = {"caps": 1, "decks": 1, "water": 2, "leaves": 3, "detail_3": 4}, 5     # kinds of surface that never share a chart or light; detail_3 stands just behind real walls

def load(m):
    """All triangles of a map: corners in model steps, part, source vertex, and a group that charts never cross (level, kind of surface). Falling water keeps no light."""
    b = f"{WORK}/unfold_{m}"; meta = json.load(open(b + ".in.json"))["parts"]; raw = open(b + ".in.bin", "rb").read(); o = 0; Q, K, V, G = [], [], [], []
    for k, p in enumerate(meta):
        q = np.frombuffer(raw, np.uint16, p["nv"] * 3, o).reshape(-1, 3); o += p["nv"] * 6; ix = np.frombuffer(raw, np.uint32, p["ni"], o).reshape(-1, 3); o += p["ni"] * 4
        kind = p["path"][1]
        if kind == "falls": continue
        Q.append(q[ix].astype(np.int64)); V.append(ix.astype(np.int64)); K.append(np.full(len(ix), k)); G.append(np.full(len(ix), GROUPS * (p["path"][0] == "lower") + GROUP.get(kind, 0)))
    Q, K, V, G = map(np.concatenate, (Q, K, V, G)); n = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]); k = (n != 0).any(1)        # triangles without any area are dropped
    return meta, Q[k], K[k], V[k], G[k], meta[0]["scale"]

def neighbours(P, Q, G, near=.012, step=.05):
    """Pairs of triangles that share an edge, or whose loose edges lie against each other (most floors are loose pieces)."""
    n = len(Q); key = ((G[:, None] << 48) | (Q[:, :, 0] << 32) | (Q[:, :, 1] << 16) | Q[:, :, 2]).ravel(); _, w = np.unique(key, return_inverse=True); w = w.reshape(-1, 3)
    a = w.ravel(); b = np.roll(w, -1, 1).ravel(); e = np.minimum(a, b) * (w.max() + 1) + np.maximum(a, b); t = np.repeat(np.arange(n), 3); o = np.argsort(e, kind="stable"); e, s = e[o], t[o]
    same = e[1:] == e[:-1]; pairs = [np.c_[s[:-1][same], s[1:][same]]]; lone = np.ones(len(e), bool); lone[1:] &= ~same; lone[:-1] &= ~same; c = o[lone]        # edges nobody shares
    A = P.reshape(-1, 3)[c]; B = np.roll(P, -1, 1).reshape(-1, 3)[c]; L = np.linalg.norm(B - A, axis=1); m = np.maximum(1, np.ceil(L / step)).astype(int); i = np.repeat(np.arange(len(c)), m); f = (np.arange(len(i)) - np.repeat(np.cumsum(m) - m, m) + .5) / m[i]
    S = A[i] + (B - A)[i] * f[:, None]; D = (B - A) / np.maximum(L, 1e-9)[:, None]
    # each sample against the lines of the edges around it
    T = cKDTree(S); far = step / 2 + near
    for lo in range(0, len(S), 200000):
        h = T.query_ball_point(S[lo:lo + 200000], far, return_sorted=False); cnt = np.fromiter(map(len, h), int, len(h)); x = np.repeat(np.arange(lo, lo + len(h)), cnt); y = np.fromiter((v for l in h for v in l), int, cnt.sum())
        k = (t[c[i[x]]] != t[c[i[y]]]) & (G[t[c[i[x]]]] == G[t[c[i[y]]]]); x, y = x[k], y[k]; r = S[x] - S[y]; d = D[i[y]]; u = (r * d).sum(1); k = np.linalg.norm(r - u[:, None] * d, axis=1) < near; q = np.sort(np.c_[t[c[i[x[k]]]], t[c[i[y[k]]]]], 1); pairs.append(np.unique(q, axis=0))
    p = np.unique(np.sort(np.concatenate(pairs), 1), axis=0); p = p[p[:, 0] != p[:, 1]]; p = np.r_[p, p[:, ::-1]]; p = p[np.argsort(p[:, 0], kind="stable")]
    return np.r_[0, np.cumsum(np.bincount(p[:, 0], minlength=n))], p[:, 1].copy()

@njit(cache=True)
def grow(lab, first, at, nb, N, A, lo, hi, order, cos, wide):   # cos: per triangle, as thin ones may bend more
    """Charts grown from the largest free triangle over neighbours that face about the same way, flattest first."""
    c = first; n = len(A); seen = np.full(n, -1, np.int64)
    for s in order:
        if lab[s] >= 0: continue
        m = N[s] * A[s]; u = N[s].copy(); a = lo[s].copy(); b = hi[s].copy(); heap = [(0., s)]; seen[s] = c
        while len(heap):
            _, t = heappop(heap)
            if lab[t] >= 0 or (t != s and N[t] @ u < cos[t]): continue
            ok = True
            for k in range(3):
                if max(b[k], hi[t, k]) - min(a[k], lo[t, k]) > wide: ok = False
            if not ok: continue
            lab[t] = c; m += N[t] * A[t]; u = m / np.sqrt(m @ m)
            for k in range(3): a[k] = min(a[k], lo[t, k]); b[k] = max(b[k], hi[t, k])
            for j in range(at[t], at[t + 1]):
                v = nb[j]
                if lab[v] < 0 and seen[v] != c:
                    d = N[v] @ u
                    if d >= cos[v]: seen[v] = c; heappush(heap, (1 - d, v))
        c += 1
    return c

@njit(cache=True)
def absorb(lab, at, nb, N, A, u, small, cos):
    """Charts too small to matter join the neighbour that faces most like them. Returns how many did."""
    nc = len(u); to = np.full(nc, -1, np.int64); best = np.full(nc, cos)
    for t in range(len(lab)):
        c = lab[t]
        if not small[c]: continue
        for j in range(at[t], at[t + 1]):
            o = lab[nb[j]]
            if o != c and (not small[o] or o < c) and u[c] @ u[o] > best[c]: best[c] = u[c] @ u[o]; to[c] = o
    for c in range(nc):
        if to[c] >= 0 and to[to[c]] >= 0: to[c] = -1        # no chains
    for t in range(len(lab)):
        if to[lab[t]] >= 0: lab[t] = to[lab[t]]
    return (to >= 0).sum()

def leaflets(V, K):
    """Every leaf as one chart of two by one texels, whatever its fold: each of its halves holds the middle of one. Places, chart and size."""
    key = K[:, None] * (V.max(initial=0) + 1) + V; _, v = np.unique(key, return_inverse=True); v = v.reshape(-1, 3); n = v.max(initial=-1) + 1
    _, l = connected_components(coo_matrix((np.ones(len(v) * 2), (np.r_[v[:, 0], v[:, 1]], np.r_[v[:, 1], v[:, 2]])), (n, n)), False); _, lab = np.unique(l[v[:, 0]], return_inverse=True) if len(v) else (0, np.zeros(0, np.int64)); nc = lab.max(initial=-1) + 1
    I = np.zeros((len(v), 3, 2), np.int64); one = np.array([[0, 0], [2 * SUB, 0], [0, SUB]]); other = np.array([[2 * SUB, SUB], [0, SUB], [2 * SUB, 0]])
    for T in np.split(np.argsort(lab, kind="stable"), np.cumsum(np.bincount(lab, minlength=nc))[:-1]) if nc else []:
        if len(T) == 1: I[T[0]] = one; continue
        assert len(T) == 2, "a leaf is two triangles along one fold"
        for t, u, half in ((T[0], T[1], one), (T[1], T[0], other)): I[t] = np.roll(half, np.flatnonzero(~np.isin(v[t], v[u]))[0], 0)      # the free corners lie opposite each other
    return I, lab.astype(np.int64), np.full(nc, 2), np.full(nc, 1)

def means(lab, N, A, nc):
    m = np.stack([np.bincount(lab, N[:, k] * A, nc) for k in range(3)], 1); return m / np.maximum(np.linalg.norm(m, axis=1), 1e-12)[:, None]

def flatten(P, lab, N, A, nc):
    """Each chart seen straight on, in scene units."""
    u = means(lab, N, A, nc); x = np.cross(np.where(np.abs(u[:, 1:2]) > .9, [[0., 0, 1]], [[0., 1, 0]]), u); x /= np.linalg.norm(x, axis=1)[:, None]; y = np.cross(u, x); r = P - P[:, :1].mean(0)
    return np.stack([np.einsum("tck,tk->tc", r, x[lab]), np.einsum("tck,tk->tc", r, y[lab])], 2), u

@njit(cache=True)
def turned(F, st, tri, nc, tries=48):
    """Turns every chart to its tightest upright box, trying the directions of its longest edges."""
    for c in range(nc):
        T = tri[st[c]:st[c + 1]]; n = len(T) * 3; L = np.empty(n); H = np.empty(n)
        for i in range(n):
            a = F[T[i // 3], i % 3]; b = F[T[i // 3], (i % 3 + 1) % 3]; L[i] = np.hypot(b[0] - a[0], b[1] - a[1]); H[i] = np.arctan2(b[1] - a[1], b[0] - a[0])
        best = 1e30; ang = 0.
        for i in np.argsort(-L)[:tries]:
            co, si = np.cos(H[i]), np.sin(H[i]); x0 = y0 = 1e30; x1 = y1 = -1e30
            for t in T:
                for k in range(3):
                    x = F[t, k, 0] * co + F[t, k, 1] * si; y = F[t, k, 1] * co - F[t, k, 0] * si; x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
            if (x1 - x0) * (y1 - y0) < best * .9999: best = (x1 - x0) * (y1 - y0); ang = H[i]
        co, si = np.cos(ang), np.sin(ang)
        for t in T:
            for k in range(3): x, y = F[t, k]; F[t, k, 0] = x * co + y * si; F[t, k, 1] = y * co - x * si

@njit(cache=True)
def centres(a, b, c, w, h, out, rim=True):
    """Texels whose middle lies in a triangle given in 1/16 texels; a shared edge belongs to one side only, as on a GPU. Returns how many."""
    ar = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); n = 0
    if ar == 0: return 0
    if ar < 0: b, c = c, b
    for y in range(max(0, min(a[1], b[1], c[1]) // SUB), min(h - 1, max(a[1], b[1], c[1]) // SUB) + 1):
        for x in range(max(0, min(a[0], b[0], c[0]) // SUB), min(w - 1, max(a[0], b[0], c[0]) // SUB) + 1):
            X = x * SUB + SUB // 2; Y = y * SUB + SUB // 2; ok = True
            for p, q in ((a, b), (b, c), (c, a)):
                dx = q[0] - p[0]; dy = q[1] - p[1]; e = dx * (Y - p[1]) - dy * (X - p[0])
                if e < 0 or (e == 0 and not (rim and (dy < 0 or (dy == 0 and dx > 0)))): ok = False; break
            if ok:
                if n < len(out): out[n] = y * w + x
                n += 1
    return n

@njit(cache=True)
def clashes(I, st, tri, nc, W, H):
    """Triangles that lie over an earlier one of their chart. A texel shared along an edge does not count."""
    bad = np.zeros(len(I), np.bool_); out = np.empty(SIZE * SIZE, np.int32)
    for c in range(nc):
        if st[c + 1] - st[c] < 2: continue
        own = np.zeros(W[c] * H[c], np.bool_)
        for t in tri[st[c]:st[c + 1]]:
            n = centres(I[t, 0], I[t, 1], I[t, 2], W[c], H[c], out); hit = 0
            for j in range(n): hit += own[out[j]]
            if hit > 1 and hit * 4 > n: bad[t] = True
            else:
                for j in range(n): own[out[j]] = True
    return bad

@njit(cache=True)
def dark(I, st, tri, nc, W, H):
    """Thin triangles, in a chart of several, that lie more than two texels from any lit one."""
    bad = np.zeros(len(I), np.bool_); out = np.empty(SIZE * SIZE, np.int32)
    for c in range(nc):
        if st[c + 1] - st[c] < 2: continue
        own = np.zeros((H[c], W[c]), np.bool_)
        for t in tri[st[c]:st[c + 1]]:
            n = centres(I[t, 0], I[t, 1], I[t, 2], W[c], H[c], out)
            for j in range(n): own[out[j] // W[c], out[j] % W[c]] = True
        for t in tri[st[c]:st[c + 1]]:
            for k in range(4):
                x = y = 0.
                for j in range(3): e = 1 / 3 if k == 3 else .6 if j == k else .2; x += I[t, j, 0] * e / SUB; y += I[t, j, 1] * e / SUB
                if not own[max(0, int(y) - 2):int(y) + 3, max(0, int(x) - 2):int(x) + 3].any(): bad[t] = True; break
    return bad

@njit(cache=True)
def sized(F, st, tri, nc, d, I, W, H):
    """Charts in 1/16 texels from their own corner. Very thin ones are widened until they hold the middle of a texel."""
    out = np.empty(SIZE * SIZE, np.int32); none = 0
    for c in range(nc):
        T = tri[st[c]:st[c + 1]]; lo = np.array([1e30, 1e30]); hi = -lo
        for t in T:
            for k in range(3):
                for j in range(2): lo[j] = min(lo[j], F[t, k, j]); hi[j] = max(hi[j], F[t, k, j])
        least = TINY; done = False; shift = 0
        while not done and least < 6:
            s = np.array([max(d[c], least / max(hi[j] - lo[j], 1e-6)) for j in range(2)])
            for sh in range(4 if max(s[0], s[1]) > d[c] or least > TINY else 1):
                ox, oy = STEP // 2 + (sh % 2) * STEP, STEP // 2 + (sh // 2) * STEP; w = h = 1        # never on a middle
                for t in T:
                    for k in range(3): I[t, k, 0] = int(round((F[t, k, 0] - lo[0]) * s[0] * SUB / STEP)) * STEP + ox; I[t, k, 1] = int(round((F[t, k, 1] - lo[1]) * s[1] * SUB / STEP)) * STEP + oy; w = max(w, I[t, k, 0]); h = max(h, I[t, k, 1])
                W[c] = (w + SUB - 1) // SUB; H[c] = (h + SUB - 1) // SUB
                for t in T:
                    if centres(I[t, 0], I[t, 1], I[t, 2], W[c], H[c], out, False) > 0: done = True; break
                if done: break
            least *= 1.25
        none += not done
    return none

@njit(cache=True)
def touched(T, I, w, h):
    """Every texel a chart touches, however little."""
    M = np.zeros((h, w), np.uint8)
    for t in T:
        p = I[t]; y0 = min(p[0, 1], p[1, 1], p[2, 1]); y1 = max(p[0, 1], p[1, 1], p[2, 1])
        for y in range(y0 // SUB, min(h, (y1 + SUB - 1) // SUB)):
            a, b = y * SUB, y * SUB + SUB; l = 1e30; r = -1e30
            for k in range(3):
                x, v = p[k]; X, V = p[(k + 1) % 3]
                if a <= v <= b: l = min(l, x); r = max(r, x)
                for e in (a, b):
                    if (v < e < V) or (V < e < v): z = x + (X - x) * (e - v) / (V - v); l = min(l, z); r = max(r, z)
            for x in range(int(np.floor(l / SUB + 1e-6)), min(w, int(np.ceil(r / SUB - 1e-6)))): M[y, x] = 1
    return M

@njit(cache=True)
def cells(M, s):
    """A mask at 1/s of its size as a list of cells, its rim first because that is where it hits others."""
    h, w = (M.shape[0] + s - 1) // s, (M.shape[1] + s - 1) // s; B = np.zeros((h + 2, w + 2), np.uint8)
    for y in range(M.shape[0]):
        for x in range(M.shape[1]):
            if M[y, x]: B[y // s + 1, x // s + 1] = 1
    R = np.empty((h * w, 2), np.int64); n = 0
    for inner in (0, 1):
        for y in range(1, h + 1):
            for x in range(1, w + 1):
                if B[y, x] and (B[y - 1, x] and B[y + 1, x] and B[y, x - 1] and B[y, x + 1]) == inner: R[n, 0] = y - 1; R[n, 1] = x - 1; n += 1
        if not inner: rim = n
    # mixed, so that a hit is found within a few looks
    for i in range(rim - 1, 0, -1):
        j = (i * 7919 + 13) % (i + 1)
        for k in range(2): R[i, k], R[j, k] = R[j, k], R[i, k]
    return R[:n].copy(), rim, h, w

@njit(cache=True)
def fits(O, R, n, y, x):
    for i in range(n):
        if O[y + R[i, 0], x + R[i, 1]]: return False
    return True

@njit(cache=True)
def pack(I, st, tri, order, W, H, X, Y, Z):
    """Places the charts, largest first, each in the first gap it fits. Returns how many found no room."""
    O = {1: np.zeros((SIZE, SIZE), np.uint8), 2: np.zeros((SIZE // 2, SIZE // 2), np.uint8), 4: np.zeros((SIZE // 4, SIZE // 4), np.uint8), 8: np.zeros((SIZE // 8, SIZE // 8), np.uint8)}
    last = {(0, 0, 0): 0}; lost = 0
    for c in order:
        T = tri[st[c]:st[c + 1]]; M0 = touched(T, I, W[c], H[c]); a, b = min(W[c], H[c]), max(W[c], H[c]); s = 8 if a >= 160 else 4 if a >= 56 else 2 if a >= 20 else 1
        best = SIZE * SIZE; bz = -1; g = 1 if a < 16 else a // 8; key = (s, a // g * 1000 + g, b // max(1, b // 8 if b >= 16 else 1)) ; G = O[s]; n = SIZE // s
        for z in range(4 if s > 1 else 2):
            M = M0 if z == 0 else M0.T[:, ::-1].copy() if z == 1 else M0[::-1, ::-1].copy() if z == 2 else M0.T[::-1].copy()
            R, rim, h, w = cells(M, s); k2 = (key[0] * 10 + z, key[1], key[2]); p = last.get(k2, 0)
            for p in range(p, min(best, n * (n - h + 1))):
                y, x = p // n, p % n
                if x + w <= n and fits(G, R, len(R), y, x): best = p; bz = z; break
            else: p = min(best, n * n)
            last[k2] = p
        if bz < 0: lost += 1; X[c] = -1; continue
        M = M0 if bz == 0 else M0.T[:, ::-1].copy() if bz == 1 else M0[::-1, ::-1].copy() if bz == 2 else M0.T[::-1].copy()
        y, x = best // n * s, best % n * s; h, w = M.shape; F = O[1]
        # the coarse search leaves slack: push it up and left as far as it goes
        if s > 1:
            R, rim, _, _ = cells(M, 1)
            for _ in range(3):
                q = y + x
                while y > 0 and fits(F, R, rim, y - 1, x): y -= 1
                while x > 0 and fits(F, R, rim, y, x - 1): x -= 1
                if y + x == q: break
        X[c], Y[c], Z[c] = x, y, bz
        for j in range(h):
            run = -99
            for i in range(w + GAP):
                if i < w and M[j, i]: run = i
                if i < w and M[j, i] or i - run <= GAP:
                    for e in range(max(0, y + j - GAP), min(SIZE, y + j + GAP + 1)):
                        if x + i < SIZE: F[e, x + i] = 1
            run = 9999999
            for i in range(w - 1, -GAP - 1, -1):
                if i >= 0 and M[j, i]: run = i
                elif run - i <= GAP and x + i >= 0:
                    for e in range(max(0, y + j - GAP), min(SIZE, y + j + GAP + 1)): F[e, x + i] = 1
        for l in (2, 4, 8):
            B = O[l]
            for j in range(max(0, y - GAP), min(SIZE, y + h + GAP)):
                for i in range(max(0, x - GAP), min(SIZE, x + w + GAP)):
                    if F[j, i]: B[j // l, i // l] = 1
    return lost

def placed(I, lab, W, H, X, Y, Z):
    """Charts turned as packed, in 1/16 texels of the atlas."""
    x, y, w, h, z = I[:, :, 0], I[:, :, 1], (W[lab] * SUB)[:, None], (H[lab] * SUB)[:, None], Z[lab][:, None]
    u = np.select([z == 0, z == 1, z == 2], [x, h - y, w - x], y); v = np.select([z == 0, z == 1, z == 2], [y, x, h - y], w - x); return np.minimum(np.stack([u + X[lab][:, None] * SUB, v + Y[lab][:, None] * SUB], 2), SIZE * SUB - 1)        # the far edge itself does not fit in 16 bits

def listed(lab, nc, A):
    """The triangles of every chart, largest first."""
    return np.r_[0, np.cumsum(np.bincount(lab, minlength=nc))], np.lexsort((-A, lab))

def ranked(W, H, st, tri):
    """Large charts first. Small ones of about one size follow each other as in the file, which keeps them together and packs better."""
    a, b = np.minimum(W, H), np.maximum(W, H); big = a * b + b * b * .5; step = np.where(b > 40, 0, np.ceil(b / 3)); return np.lexsort((np.minimum.reduceat(tri, st[:-1]), -np.where(b > 40, big, step)))

def run(m, d=0.):
    t0 = time.time(); say = lambda *a: print(f"   {m} {time.time() - t0:.0f}s", *a, flush=True)
    subprocess.run(["node", "unfold.mjs", "dump", m, f"{WORK}/unfold_{m}"], cwd=HERE, check=True)
    meta, Q, K, V, G, q = load(m); of = json.load(open(f"{WORK}/unfold_{m}.in.json"))["of"]; k = G % GROUPS == 3; KV = [np.r_[a[~k], a[k]] for a in (K, V)]; leaf = leaflets(V[k], K[k]); Q, K, V, G = (a[~k] for a in (Q, K, V, G)); P = Q * q; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); A = np.linalg.norm(N, axis=1); N /= A[:, None]; A /= 2; order = np.argsort(-A)
    at, nb = neighbours(P, Q, G); say("triangles", len(Q), "pairs", len(nb) // 2)
    down = N[:, 1]; d = d or np.sqrt(.7 * SIZE * SIZE / (A * np.where(G % GROUPS == 2, WET, np.where(down > .5, 1, np.where(down < -.5, DOWN, SIDE))) ** 2).sum()); high = 2 * A / np.linalg.norm(P - np.roll(P, 1, 1), axis=2).max(1) * d; bend = np.cos(np.radians(np.where(high < THIN, LOOSE, TURN)))
    lab = np.full(len(Q), -1); nc = grow(lab, 0, at, nb, N, A, P.min(1), P.max(1), order, bend, WIDE); say("charts", nc)
    for least in (4, 8, 16):        # texels
        small = np.bincount(lab, A, nc) * d * d < least; absorb(lab, at, nb, N, A, means(lab, N, A, nc), small, np.cos(np.radians(JOIN))); _, lab = np.unique(lab, return_inverse=True); nc = lab.max() + 1
    say("after joining small ones", nc)
    thin = np.zeros(len(Q), bool)
    def shape():
        F, u = flatten(P, lab, N, A, nc); st, tri = listed(lab, nc, A); turned(F, st, tri, nc); wet = np.zeros(nc, bool); wet[lab[G % GROUPS == 2]] = True
        return F, u, st, tri, np.where(wet, WET, np.where(u[:, 1] > .5, 1, np.where(u[:, 1] < -.5, DOWN, SIDE)))
    def measure(S, d): F, u, st, tri, w = S; I = np.zeros(F.shape, np.int64); W = np.zeros(nc, np.int64); H = W.copy(); none = sized(F, st, tri, nc, w * d, I, W, H); return I, W, H, none
    def apart(d):
        """Charts that fold over themselves lose the triangles on top, which make charts of their own."""
        nonlocal nc
        for r in range(15):
            S = shape(); I, W, H, none = measure(S, d); a = (I, S[2], S[3], nc, W, H); bad = clashes(*a); k = dark(*a) & ~bad if r < 12 else bad & False
            if not (bad | k).any(): break
            # thin strips left without light get a chart of their own, and each triangle one if that is not enough
            lone = np.flatnonzero(k & thin); lab[bad | k] = -1; lab[lone] = nc + np.arange(len(lone)); thin[k] = True; nc = grow(lab, nc + len(lone), at, nb, N, A, P.min(1), P.max(1), order, bend, WIDE)
            _, l = np.unique(lab, return_inverse=True); lab[:] = l; nc = lab.max() + 1
        return S, I, W, H, none, bad.sum()
    def attempt(d):
        S, I, W, H, none, left = apart(d); I, l, W, H = np.r_[I, leaf[0]], np.r_[lab, leaf[1] + nc], np.r_[W, leaf[2]], np.r_[H, leaf[3]]; X, Y, Z = (np.zeros(len(W), np.int64) for _ in range(3))
        st, tri = listed(l, len(W), np.r_[A, np.zeros(len(leaf[1]))]); lost = pack(I, st, tri, ranked(W, H, st, tri), W, H, X, Y, Z); say(f"density {d:.1f} charts {nc} leaves {len(leaf[2])} without a texel {none} still folded {left} no room for {lost}")
        return None if lost else (l, placed(I, l, W, H, X, Y, Z), d)
    # the closest packing that still fits
    best = attempt(d); up = best is not None
    for _ in range(12):
        d *= 1.02 if up else .98; r = attempt(d)
        if up and r is None: break
        best = r or best
        if not up and r: break
    write(m, meta, *KV, *best, of); say("written")

def write(m, meta, K, V, lab, UV, d, of):
    """of: which model the layout belongs to, see unfold.mjs."""
    b = f"{WORK}/unfold_{m}"; parts, chunks = [], []
    for k in range(len(meta)):
        if not (K == k).any(): parts.append(None); continue
        i = np.flatnonzero(K == k); first = np.full(lab.max() + 1, 1 << 40); np.minimum.at(first, lab[i], i); i = i[np.argsort(first[lab[i]], kind="stable")]        # chart by chart, else in file order
        v = V[i].ravel(); c = np.repeat(lab[i], 3); uv = UV[i].reshape(-1, 2); key = v << 32 | uv[:, 0] << 16 | uv[:, 1]; _, f, ix = np.unique(key, return_index=True, return_inverse=True)
        parts.append({"nv": len(f), "ni": len(v)}); chunks += [v[f].astype(np.uint32), uv[f].astype(np.uint16), ix.astype(np.uint32), c[f].astype(np.uint32)]
    with open(b + ".out.bin", "wb") as f:
        for a in chunks: f.write(a.tobytes())
    json.dump({"map": m, "size": SIZE, "density": round(d, 2), "of": of, "parts": parts}, open(b + ".out.json", "w")); subprocess.run(["node", "unfold.mjs", "pack", m, b], cwd=HERE, check=True)

@njit(cache=True)
def painted(UV, lab, own, near):
    """Draws all charts: whose middle-of-texel each is, which texels are touched at all, and how many middles two triangles share."""
    out = np.empty(SIZE * SIZE, np.int32); inner = between = 0; has = np.full(lab.max() + 1, -1, np.int64)
    for t in range(len(UV)):
        n = centres(UV[t, 0], UV[t, 1], UV[t, 2], SIZE, SIZE, out); has[lab[t]] = max(has[lab[t]], 0) + n
        for j in range(n):
            y, x = out[j] // SIZE, out[j] % SIZE
            if own[y, x] < 0: own[y, x] = lab[t]
            elif own[y, x] == lab[t]: inner += 1
            else: between += 1
        p = UV[t]; lo = np.array([p[:, 0].min() // SUB, p[:, 1].min() // SUB]); w = (p[:, 0].max() + SUB - 1) // SUB - lo[0]; h = (p[:, 1].max() + SUB - 1) // SUB - lo[1]; M = touched(np.array([0]), (p - lo * SUB).reshape(1, 3, 2), max(w, 1), max(h, 1))
        for y in range(M.shape[0]):
            for x in range(M.shape[1]):
                if M[y, x]: near[y + lo[1], x + lo[0]] = lab[t] if near[y + lo[1], x + lo[0]] in (-1, lab[t]) else -2
    return inner, between, (has == 0).sum()

@njit(cache=True)
def closest(near):
    """The smallest number of untouched texels between two charts."""
    least = 99
    for y in range(SIZE):
        for x in range(SIZE):
            a = near[y, x]
            if a == -1: continue
            if a == -2: return -1
            for j in range(0, GAP + 3):
                for i in range(-GAP - 2, GAP + 3):
                    if y + j < SIZE and 0 <= x + i < SIZE and near[y + j, x + i] >= 0 and near[y + j, x + i] != a: least = min(least, max(j, abs(i)) - 1)
    return least

def finished(m):
    """The finished file, read through the viewer's own code. Per triangle: part, source corners, places in the atlas, chart, corners in space; and whether all triangles are there and turn the same way."""
    b = f"{WORK}/unfold_{m}"; [subprocess.run(["node", "unfold.mjs", j, m, b], cwd=HERE, check=True) for j in ("dump", "check")]; meta, Q, K, V, G, q = load(m); back = json.load(open(b + ".back.json")); of = json.load(open(b + ".in.json"))["of"]; raw, src = open(b + ".back.bin", "rb").read(), open(b + ".in.bin", "rb").read(); charts = np.fromfile(b + ".charts.bin", np.uint32).astype(np.int64); o = base = so = 0; KK, R, UV, lab, P, same = [], [], [], [], [], True
    assert len(charts) == sum(p["nv"] for p in back["parts"] if p), f"{m}: the charts in {WORK} belong to another file, run it in full"
    # the same triangles, turning the same way, whichever corner comes first
    rot = lambda t: np.sort(np.take_along_axis(t, (np.argmin(t, 1)[:, None] + np.arange(3)) % 3, 1).astype(np.int64) @ np.array([1 << 40, 1 << 20, 1]))
    for k, (p, w) in enumerate(zip(back["parts"], meta)):
        at = np.frombuffer(src, np.uint16, w["nv"] * 3, so).reshape(-1, 3); so += w["nv"] * 6 + w["ni"] * 4
        if p is None: same &= w["path"][1] == "falls"; continue
        f = np.frombuffer(raw, np.uint32, p["nv"], o).astype(np.int64); o += p["nv"] * 4; uv = np.frombuffer(raw, np.uint16, p["nv"] * 2, o).reshape(-1, 2).astype(np.int64); o += p["nv"] * 4; i = np.frombuffer(raw, np.uint32, p["ni"], o).reshape(-1, 3); o += p["ni"] * 4
        same &= bool(np.array_equal(rot(f[i]), rot(V[K == k]))); KK.append(np.full(len(i), k)); R.append(f[i]); UV.append(uv[i]); lab.append(charts[base + i[:, 0]]); P.append(at[f[i]] * q); base += p["nv"]
    return (meta, back, *map(np.concatenate, (KK, R, UV, lab, P)), same, base, of)

@njit(cache=True)
def dimmed(UV, lab, own, far=2):
    """Triangles with a spot more than two texels from the light of their own chart."""
    bad = np.zeros(len(UV), np.bool_); one = np.zeros(1, np.int64)
    for t in range(len(UV)):
        p = UV[t]; lo = np.array([p[:, 0].min() // SUB, p[:, 1].min() // SUB]); w = (p[:, 0].max() + SUB - 1) // SUB - lo[0]; h = (p[:, 1].max() + SUB - 1) // SUB - lo[1]; M = touched(one, (p - lo * SUB).reshape(1, 3, 2), max(w, 1), max(h, 1))
        if not M.any(): M[0, 0] = 1        # a line along the edge of a texel
        for y in range(M.shape[0]):
            for x in range(M.shape[1]):
                if M[y, x] and not bad[t] and own[y + lo[1], x + lo[0]] != lab[t]: bad[t] = not (own[max(0, y + lo[1] - far):y + lo[1] + far + 1, max(0, x + lo[0] - far):x + lo[0] + far + 1] == lab[t]).any()
    return bad

@njit(cache=True)
def moved(U, V, lab, near):
    """Moves triangles to a new place where every texel they touch there keeps its distance from other charts. near: the texels each chart touches."""
    one = np.zeros(1, np.int64)
    for t in range(len(U)):
        p = V[t]; x0 = p[:, 0].min() // SUB; y0 = p[:, 1].min() // SUB; M = touched(one, (p - np.array([x0, y0]) * SUB).reshape(1, 3, 2), (p[:, 0].max() + SUB - 1) // SUB - x0, (p[:, 1].max() + SUB - 1) // SUB - y0); ok = True
        for y, x in zip(*np.nonzero(M)):
            if near[y + y0, x + x0] == lab[t]: continue
            for v in near[max(0, y + y0 - GAP):y + y0 + GAP + 1, max(0, x + x0 - GAP):x + x0 + GAP + 1].flat: ok &= v == -1 or v == lab[t]
        if not ok: continue
        U[t] = p
        for y, x in zip(*np.nonzero(M)): near[y + y0, x + x0] = lab[t]

@njit(cache=True)
def within(p, near, c):
    """Whether a triangle touches only texels its chart already touches."""
    x0 = p[:, 0].min() // SUB; y0 = p[:, 1].min() // SUB; M = touched(np.zeros(1, np.int64), (p - np.array([x0, y0]) * SUB).reshape(1, 3, 2), max(1, (p[:, 0].max() + SUB - 1) // SUB - x0), max(1, (p[:, 1].max() + SUB - 1) // SUB - y0))
    for y, x in zip(*np.nonzero(M)):
        if near[y + y0, x + x0] != c: return False
    return True

def tucked(UV, lab, near):
    """Thin triangles that are a chart of their own, moved by part of a texel so that their long side runs just beside a row of middles: the tips then catch light almost to the end."""
    U = UV.copy(); s = np.flatnonzero(np.bincount(lab)[lab] == 1)
    for a in (0, 1):
        c = U[s, :, a]; k = c == np.roll(c, -1, 1); i = np.argmax(k, 1); row = np.arange(len(s)); e, top = c[row, i], c[row, (i + 2) % 3]; n = e // SUB * SUB + np.where(top > e, SUB // 2 - 1, SUB // 2 + 1); ok = k.any(1) & ~k.all(1) & (np.abs(top - n) >= SUB // 2)
        for j in (0, 1): U[s[ok], (i[ok] + j) % 3, a] = n[ok]
    old = UV[s]; moved(old, U[s], lab[s], near); U[s] = old; return U

@njit(cache=True)
def owners(UV):
    """Which triangle each texel belongs to."""
    who = np.full((SIZE, SIZE), -1, np.int32); out = np.empty(SIZE * SIZE, np.int32)
    for t in range(len(UV)):
        for j in range(centres(UV[t, 0], UV[t, 1], UV[t, 2], SIZE, SIZE, out)): who[out[j] // SIZE, out[j] % SIZE] = t
    return who

def spaced(P, UV, t, x):
    """Where a place in the atlas lies in space, by the triangle it is in."""
    a, b, c = (UV[t, k].astype(float) for k in range(3)); u, v, w = b - a, c - a, x - a; d = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]; i = (w[:, 0] * v[:, 1] - w[:, 1] * v[:, 0]) / d; j = (u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]) / d
    return P[t, 0] + (P[t, 1] - P[t, 0]) * i[:, None] + (P[t, 2] - P[t, 0]) * j[:, None]

def mend(m):
    """Thin triangles with a spot too far from any light of their own chart. Those of some width get a free place of their own; the rest become a line without area through lit texels of the surface beside them, so they cover nothing but take its light along their length."""
    t0 = time.time(); meta, back, K, V, UV, lab, P, same, _, of = finished(m); assert same and back.get("of", of) == of, f"{m}: made for another model, run it in full"; d = back["density"]; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); A = np.linalg.norm(N, axis=1); N /= A[:, None]; side = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2); longest = side.argmax(1); L = side.max(1); H = A / L
    kind = np.array([GROUP.get(p["path"][1], 0) + GROUPS * (p["path"][0] == "lower") for p in meta])[K]; count = [0, 0, 0]; off = []; own = np.full((SIZE, SIZE), -1, np.int32); near = own.copy(); painted(UV, lab, own, near); UV = tucked(UV, lab, near); flat = np.zeros(len(P), bool)
    for turn in range(40):
        own[:] = near[:] = -1; painted(UV, lab, own, near); bad = np.flatnonzero(dimmed(UV, lab, own)); print(f"   {m} {time.time() - t0:.0f}s without light of their own: {len(bad)}", flush=True)
        if not len(bad): break
        # lit texels with lit ones of the same chart all around them (any lit one in charts too thin to have such), and where they are in space
        who = owners(UV); out = np.zeros(len(P) + 1, bool); out[bad] = True; who[out[who]] = -1; c = np.append(lab, -1).astype(np.float32)[who]; deep = (cv2.erode(c, np.ones((3, 3))) == c) & (cv2.dilate(c, np.ones((3, 3))) == c) & (c >= 0); thick = np.zeros(lab.max() + 2, bool); thick[c[deep].astype(int)] = True; deep |= (c >= 0) & ~thick[c.astype(np.int32)]; deep[[0, -1]] = deep[:, [0, -1]] = False
        few = np.append(np.bincount(who[deep], minlength=len(P)) < 16, False); k = few[who]; k[::2, ::2] = True; y, x = np.nonzero(deep & k); del k; T = who[y, x]; S = np.concatenate([spaced(P, UV, T[j:j + 300000], np.c_[x[j:j + 300000], y[j:j + 300000]] * SUB + SUB / 2).astype(np.float32) for j in range(0, max(1, len(T)), 300000)]); free = None
        for g in np.unique(kind[bad]):
            G = np.flatnonzero(kind[T] == g); tree = cKDTree(S[G])
            for t in bad[kind[bad] == g][np.argsort(-H[bad[kind[bad] == g]])]:
                i = longest[t]; o = np.roll(np.arange(3), -i); a, b, top = P[t, o]; f = np.clip((top - a) @ (b - a) / L[t] ** 2, 0, 1)
                if H[t] * d > 2 and not flat[t]:
                    if free is None: free = (cv2.dilate((near != -1).astype(np.uint8), np.ones((2 * GAP + 1,) * 2)) == 0).astype(np.uint8)
                    hit = None
                    for z in (.8, .6, .45):
                        l, h = max(2, int(np.ceil(L[t] * d * z))), max(2, int(np.ceil(H[t] * d * z + .5)))
                        for turned_ in (0, 1):
                            w, q = (h, l) if turned_ else (l, h); e = cv2.erode(free, np.ones((q, 1), np.uint8), anchor=(0, 0), borderValue=0); e = cv2.erode(e, np.ones((1, w), np.uint8), anchor=(0, 0), borderValue=0); j = int(e.argmax())
                            if e.flat[j]: hit = (j % SIZE, j // SIZE); break
                        if hit: break
                    if hit:
                        u = np.array([[0, SUB // 2 - 1], [l * SUB - 1, SUB // 2 - 1], [int(f * (l * SUB - 1)), h * SUB - 1]]); u = np.c_[h * SUB - u[:, 1], u[:, 0]] if turned_ else u; UV[t, o] = u + np.array(hit) * SUB; lab[t] = lab.max() + 1; free[max(0, hit[1] - GAP):hit[1] + q + GAP, max(0, hit[0] - GAP):hit[0] + w + GAP] = 0; flat[t] = True; count[0] += 1; continue
                r, n = tree.query(P[t].mean(0), min(256, len(G))); n = G[n]; face = N[T[n]] @ N[t]; j = np.argmin(r + .15 * (1 - face) + 9 * (face < .3)); n = n[j]; s = T[n]; off.append((min(r[j], np.linalg.norm(S[n] - P[t], axis=1).min()) * 100, face[j])); here = np.array([x[n], y[n]]) * SUB + SUB // 2
                # the line the long side makes on that surface, as far as the light goes
                B = np.stack([P[s, 1] - P[s, 0], P[s, 2] - P[s, 0]], 1); J = np.stack([UV[s, 1] - UV[s, 0], UV[s, 2] - UV[s, 0]], 1) @ np.linalg.pinv(B); ends = []
                for p in (a, b):
                    go = J @ (p - P[t].mean(0)); far = np.hypot(*go); go *= min(1, np.linalg.norm(p - P[t].mean(0)) * d * SUB / max(far, 1e-9)); k = max(1, int(np.ceil(np.hypot(*go) / 8))); w = np.rint(here + go * np.arange(k + 1)[:, None] / k).astype(int); lit = (w >= 0).all(1) & (w < SIZE * SUB).all(1); q = np.clip(w // SUB, 0, SIZE - 1); lit &= deep[q[:, 1], q[:, 0]] & (c[q[:, 1], q[:, 0]] == lab[s]); ends.append(w[k if lit.all() else max(0, np.argmin(lit) - 1)])
                v = np.trunc((ends[1] - ends[0]) / 8).astype(int); line = lambda v: np.array([ends[0], ends[0] + 8 * v, ends[0] + int(round(f * 8)) * v])
                while v.any() and not within(line(v), near, lab[s]): v = np.trunc(v * .75).astype(int)
                UV[t, o] = line(v) if v.any() else here; lab[t] = lab[s]; count[1 if v.any() else 2] += 1
    print(f"   {m} {time.time() - t0:.0f}s own place {count[0]} line {count[1]} point {count[2]}; their light comes from", *(f"{v:.1f}" for v in np.quantile([o[0] for o in off] or [0], [.5, .95, 1])), "units away (half, 95%, all), turned more than 60 degrees", sum(o[1] < .5 for o in off), flush=True); _, lab = np.unique(lab, return_inverse=True); write(m, meta, K, V, lab, UV, d, of)

def check(m):
    """Measures the finished file."""
    from PIL import Image
    import gzip
    meta, back, K, R, UV, lab, P, same, base, of = finished(m); N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); A = np.linalg.norm(N, axis=1) / 2; up = N[:, 1] / 2 / A
    own = np.full((SIZE, SIZE), -1, np.int32); near = own.copy(); inner, between, none = painted(UV, lab, own, near); gap = closest(near); a, b = UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]; E = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2 / SUB ** 2; dens = lambda k: float(np.sqrt(E[k].sum() / A[k].sum())) if k.any() else 0
    kind = np.array([p["path"][1] for p in meta])[K]; wet = kind == "water"; leaf = kind == "leaves"; tree = np.zeros(lab.max() + 2, bool); tree[lab[leaf]] = True; tree = tree[own]; s = open(f"{HERE}/../../models/{m}-unfold.js", "rb").read()
    dim = dimmed(UV, lab, own)
    # no triangle may be larger than it is in space, give or take the widening of thin charts: one that is joins corners of different charts
    size = (UV.max(1) - UV.min(1)).max(1) / SUB; most = np.maximum(np.linalg.norm(P - np.roll(P, 1, 1), axis=2).max(1) * back["density"], 8) + 1; most[leaf] = 2; wide = (size > most).sum()
    r = {"map": m, "same": same, "of": back.get("of") == of, "charts": int(len(np.unique(lab))), "between": int(between), "inner": int(inner), "gap": int(gap), "none": int(none), "wide": int(wide), "dark": int(dim.sum()), "used": round(float((own >= 0).mean() * 100), 1), "touched": round(float((near >= 0).mean() * 100), 1), "floors": round(dens((up > .5) & ~wet & ~leaf), 1), "walls": round(dens((np.abs(up) <= .5) & ~leaf), 1), "under": round(dens((up < -.5) & ~leaf), 1), "water": round(dens(wet), 1), "leaves": int(len(np.unique(lab[leaf]))), "leaf%": round(float(tree.mean() * 100), 2), "raw": len(s) // 1024, "gz": len(gzip.compress(s, 9)) // 1024, "nv": base}
    col = np.random.default_rng(3).integers(70, 256, (lab.max() + 2, 3)).astype(np.uint8); col[-1] = 20; Image.fromarray(col[own]).resize((2048, 2048), Image.BOX).save(f"{REVIEW}/unfold_{m}.png"); print(json.dumps(r), "" if same and r["of"] and not (between or none or wide or dim.any()) and gap >= GAP else "   FAULT", flush=True); return r

def both(m): run(m); mend(m); return check(m)
def mended(m): mend(m); return check(m)

if __name__ == "__main__":
    a = sys.argv[1:]; jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 1; maps = [x for x in a if x in MAPS] or MAPS
    job = check if "--check" in a else mended if "--mend" in a else both
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as p: rows = list(p.map(job, maps))
    else: rows = [job(m) for m in maps]
    print("\n" + " ".join(f"{k:>8}" for k in rows[0])); [print(" ".join(f"{str(v):>8}" for v in r.values())) for r in rows]
    sys.exit(any(not r["same"] or not r["of"] or r["between"] or r["none"] or r["wide"] or r["dark"] or r["gap"] < GAP for r in rows))
