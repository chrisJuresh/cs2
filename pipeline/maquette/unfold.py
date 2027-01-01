"""A second, flat texture position for every vertex, so that the viewer can keep the light of a whole map in one picture.
   PY unfold.py <map>... [--jobs 6]     writes models/<map>-unfold.js, checks it and draws review/unfold_<map>.png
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

def load(m):
    """All triangles of a map: corners in model steps, part, source vertex, and a group that charts never cross (level, kind of surface). Falling water keeps no light."""
    b = f"{WORK}/unfold_{m}"; meta = json.load(open(b + ".in.json")); raw = open(b + ".in.bin", "rb").read(); o = 0; Q, K, V, G = [], [], [], []
    for k, p in enumerate(meta):
        q = np.frombuffer(raw, np.uint16, p["nv"] * 3, o).reshape(-1, 3); o += p["nv"] * 6; ix = np.frombuffer(raw, np.uint32, p["ni"], o).reshape(-1, 3); o += p["ni"] * 4
        kind = p["path"][1]
        if kind == "falls": continue
        Q.append(q[ix].astype(np.int64)); V.append(ix.astype(np.int64)); K.append(np.full(len(ix), k)); G.append(np.full(len(ix), 4 * (p["path"][0] == "lower") + {"caps": 1, "decks": 1, "water": 2, "leaves": 3}.get(kind, 0)))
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
    bad = np.zeros(len(I), np.bool_); out = np.empty(SIZE * SIZE * 2, np.int64)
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
    bad = np.zeros(len(I), np.bool_); out = np.empty(SIZE * SIZE * 2, np.int64)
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
    out = np.empty(SIZE * SIZE * 2, np.int64); none = 0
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
    meta, Q, K, V, G, q = load(m); k = G % 4 == 3; KV = [np.r_[a[~k], a[k]] for a in (K, V)]; leaf = leaflets(V[k], K[k]); Q, K, V, G = (a[~k] for a in (Q, K, V, G)); P = Q * q; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); A = np.linalg.norm(N, axis=1); N /= A[:, None]; A /= 2; order = np.argsort(-A)
    at, nb = neighbours(P, Q, G); say("triangles", len(Q), "pairs", len(nb) // 2)
    down = N[:, 1]; d = d or np.sqrt(.7 * SIZE * SIZE / (A * np.where(G % 4 == 2, WET, np.where(down > .5, 1, np.where(down < -.5, DOWN, SIDE))) ** 2).sum()); high = 2 * A / np.linalg.norm(P - np.roll(P, 1, 1), axis=2).max(1) * d; bend = np.cos(np.radians(np.where(high < THIN, LOOSE, TURN)))
    lab = np.full(len(Q), -1); nc = grow(lab, 0, at, nb, N, A, P.min(1), P.max(1), order, bend, WIDE); say("charts", nc)
    for least in (4, 8, 16):        # texels
        small = np.bincount(lab, A, nc) * d * d < least; absorb(lab, at, nb, N, A, means(lab, N, A, nc), small, np.cos(np.radians(JOIN))); _, lab = np.unique(lab, return_inverse=True); nc = lab.max() + 1
    say("after joining small ones", nc)
    thin = np.zeros(len(Q), bool)
    def shape():
        F, u = flatten(P, lab, N, A, nc); st, tri = listed(lab, nc, A); turned(F, st, tri, nc); wet = np.zeros(nc, bool); wet[lab[G % 4 == 2]] = True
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
    write(m, meta, *KV, *best); say("written")

def write(m, meta, K, V, lab, UV, d):
    b = f"{WORK}/unfold_{m}"; parts, chunks = [], []
    for k in range(len(meta)):
        if not (K == k).any(): parts.append(None); continue
        i = np.flatnonzero(K == k); first = np.full(lab.max() + 1, 1 << 40); np.minimum.at(first, lab[i], i); i = i[np.argsort(first[lab[i]], kind="stable")]        # chart by chart, else in file order
        v = V[i].ravel(); c = np.repeat(lab[i], 3); uv = UV[i].reshape(-1, 2); key = v * (lab.max() + 1) + c; _, f, ix = np.unique(key, return_index=True, return_inverse=True)
        parts.append({"nv": len(f), "ni": len(v)}); chunks += [v[f].astype(np.uint32), uv[f].astype(np.uint16), ix.astype(np.uint32), c[f].astype(np.uint32)]
    with open(b + ".out.bin", "wb") as f:
        for a in chunks: f.write(a.tobytes())
    json.dump({"map": m, "size": SIZE, "density": round(d, 2), "parts": parts}, open(b + ".out.json", "w")); subprocess.run(["node", "unfold.mjs", "pack", m, b], cwd=HERE, check=True)

@njit(cache=True)
def painted(UV, lab, own, near):
    """Draws all charts: whose middle-of-texel each is, which texels are touched at all, and how many middles two triangles share."""
    out = np.empty(SIZE * SIZE, np.int64); inner = between = 0; has = np.zeros(lab.max() + 1, np.int64)
    for t in range(len(UV)):
        n = centres(UV[t, 0], UV[t, 1], UV[t, 2], SIZE, SIZE, out); has[lab[t]] += n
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

def check(m):
    """Reads the finished file through the viewer's own code and measures it. """
    from PIL import Image
    import gzip
    b = f"{WORK}/unfold_{m}"; [subprocess.run(["node", "unfold.mjs", j, m, b], cwd=HERE, check=True) for j in ("dump", "check")]; meta, Q, K, V, G, q = load(m); back = json.load(open(b + ".back.json")); raw = open(b + ".back.bin", "rb").read(); o = base = 0; UV, L, R, same = [], [], [], True
    for k, p in enumerate(back["parts"]):
        if p is None: same &= meta[k]["path"][1] == "falls"; R.append(np.zeros((0, 3), np.int64)); continue
        f = np.frombuffer(raw, np.uint32, p["nv"], o); o += p["nv"] * 4; uv = np.frombuffer(raw, np.uint16, p["nv"] * 2, o).reshape(-1, 2).astype(np.int64); o += p["nv"] * 4; i = np.frombuffer(raw, np.uint32, p["ni"], o).reshape(-1, 3); o += p["ni"] * 4
        # the same triangles, turning the same way, whichever corner comes first
        rot = lambda t: np.sort(np.take_along_axis(t, (np.argmin(t, 1)[:, None] + np.arange(3)) % 3, 1).astype(np.int64) @ np.array([1 << 40, 1 << 20, 1])); same &= bool(np.array_equal(rot(f[i].astype(np.int64)), rot(V[K == k])))
        UV.append(uv[i]); L.append(i.astype(np.int64) + base); base += p["nv"]; R.append(f[i].astype(np.int64))
    # triangles in file order, with their corners in space
    lab = np.fromfile(b + ".charts.bin", np.uint32); UV, L = np.concatenate(UV), np.concatenate(L)
    lab = lab[L[:, 0]].astype(np.int64); raw = open(b + ".in.bin", "rb").read(); o = 0; P = []
    for p, r in zip(meta, R): P.append(np.frombuffer(raw, np.uint16, p["nv"] * 3, o).reshape(-1, 3)[r] * q); o += p["nv"] * 6 + p["ni"] * 4
    P = np.concatenate(P); N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); A = np.linalg.norm(N, axis=1) / 2; up = N[:, 1] / 2 / A
    own = np.full((SIZE, SIZE), -1, np.int32); near = own.copy(); inner, between, none = painted(UV, lab, own, near); gap = closest(near); a, b = UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]; E = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2 / SUB ** 2; dens = lambda k: float(np.sqrt(E[k].sum() / A[k].sum())) if k.any() else 0
    kind = np.concatenate([np.full(len(r), p["path"][1]) for p, r in zip(meta, R)]); wet = kind == "water"; leaf = kind == "leaves"; tree = np.isin(own, np.unique(lab[leaf])) if leaf.any() else np.zeros(1); s = open(f"{HERE}/../../models/{m}-unfold.js", "rb").read()
    far = cv2.distanceTransform((own < 0).astype(np.uint8), cv2.DIST_C, 3); mid = UV.mean(1) / SUB; dim = far[mid[:, 1].astype(int), mid[:, 0].astype(int)] > 2
    # no triangle may be larger than it is in space, give or take the widening of thin charts: one that is joins corners of different charts
    size = (UV.max(1) - UV.min(1)).max(1) / SUB; most = np.maximum(np.linalg.norm(P - np.roll(P, 1, 1), axis=2).max(1) * back["density"], 8) + 1; most[leaf] = 2; wide = (size > most).sum()
    r = {"map": m, "same": same, "charts": int(len(np.unique(lab))), "between": int(between), "inner": int(inner), "gap": int(gap), "none": int(none), "wide": int(wide), "dark": int(dim.sum()), "used": round(float((own >= 0).mean() * 100), 1), "touched": round(float((near >= 0).mean() * 100), 1), "floors": round(dens((up > .5) & ~wet & ~leaf), 1), "walls": round(dens((np.abs(up) <= .5) & ~leaf), 1), "under": round(dens((up < -.5) & ~leaf), 1), "water": round(dens(wet), 1), "leaves": int(len(np.unique(lab[leaf]))), "leaf%": round(float(tree.mean() * 100), 2), "raw": len(s) // 1024, "gz": len(gzip.compress(s, 9)) // 1024, "nv": int(base)}
    col = np.random.default_rng(3).integers(70, 256, (lab.max() + 1, 3)).astype(np.uint8); pic = np.where((own >= 0)[:, :, None], col[np.maximum(own, 0)], 20).astype(np.uint8); Image.fromarray(pic).resize((2048, 2048), Image.BOX).save(f"{REVIEW}/unfold_{m}.png"); print(json.dumps(r), "" if same and not (between or none or wide) and gap >= GAP else "   FAULT", flush=True); return r

def both(m): run(m); return check(m)

if __name__ == "__main__":
    a = sys.argv[1:]; jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 1; maps = [x for x in a if x in MAPS] or MAPS
    with ProcessPoolExecutor(jobs) as p: rows = list(p.map(check if "--check" in a else both, maps))
    print("\n" + " ".join(f"{k:>8}" for k in rows[0])); [print(" ".join(f"{str(v):>8}" for v in r.values())) for r in rows]
    sys.exit(any(not r["same"] or r["between"] or r["none"] or r["wide"] or r["gap"] < GAP for r in rows))
