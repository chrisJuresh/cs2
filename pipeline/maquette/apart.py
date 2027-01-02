"""Two faces in the same place take turns to be in front while a map moves, and flicker. Drops a face that lies wholly behind others in its
plane, and moves the rest a hair (a centimetre or two) apart."""
import numba as nb, numpy as np
CELL, NEAR, GAP, MOST = 24., .45, .85, 4.

@nb.njit(cache=True)
def _grid(lo, hi, dim):
    st = np.zeros(dim[0] * dim[1] * dim[2] + 1, np.int64); pos = st.copy(); ix = np.zeros(1, np.int32)
    for p in range(2):
        for i in range(len(lo)):
            for x in range(lo[i, 0], hi[i, 0] + 1):
                for y in range(lo[i, 1], hi[i, 1] + 1):
                    for z in range(lo[i, 2], hi[i, 2] + 1):
                        k = (x * dim[1] + y) * dim[2] + z
                        if p == 0: st[k + 1] += 1
                        else: ix[pos[k]] = i; pos[k] += 1
        if p == 0: st = np.cumsum(st); pos = st.copy(); ix = np.zeros(st[-1], np.int32)
    return st, ix

@nb.njit(cache=True)
def _find(X, t, T, n, org, dim, st, ix, near, cap):
    """For every sample the faces that share its plane and lie over it: sample, face, height of the sample above that face."""
    A = np.zeros((cap, 2), np.int64); H = np.zeros(cap); c = 0
    for i in range(len(X)):
        q0, q1, q2 = [min(int((X[i, a] - org[a]) / CELL), dim[a] - 1) for a in range(3)]; k = (q0 * dim[1] + q1) * dim[2] + q2; M = n[t[i]]
        for q in range(st[k], st[k + 1]):
            j = ix[q]; N = n[j]
            if j == t[i] or N[0] * M[0] + N[1] * M[1] + N[2] * M[2] < .99: continue
            d0, d1, d2 = X[i, 0] - T[j, 0, 0], X[i, 1] - T[j, 0, 1], X[i, 2] - T[j, 0, 2]; h = d0 * N[0] + d1 * N[1] + d2 * N[2]
            if abs(h) > near: continue
            ok = True
            for e in range(3):
                a, b = T[j, e], T[j, (e + 1) % 3]; w0, w1, w2 = b[0] - a[0], b[1] - a[1], b[2] - a[2]; p0, p1, p2 = X[i, 0] - a[0], X[i, 1] - a[1], X[i, 2] - a[2]
                if (w1 * p2 - w2 * p1) * N[0] + (w2 * p0 - w0 * p2) * N[1] + (w0 * p1 - w1 * p0) * N[2] < .05 * np.sqrt(w0 * w0 + w1 * w1 + w2 * w2): ok = False; break
            if ok and c < cap: A[c, 0] = i; A[c, 1] = j; H[c] = h; c += 1
    return A[:c], H[:c]

@nb.njit(cache=True)
def _push(D, V, tri, way, need):
    for i in range(len(tri)):
        for e in range(3):
            v = V[tri[i], e]; a = D[v, 0] * way[i, 0] + D[v, 1] * way[i, 1] + D[v, 2] * way[i, 2]
            if a < need[i]: D[v] += (need[i] - a) * way[i]

def _normals(T): n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); l = np.linalg.norm(n, axis=1); return n / np.maximum(l, 1e-9)[:, None], l / 2

def meet(T, near=NEAR, seed=0):
    """Samples of triangles that share their plane with another: triangle, the other, height above it, area each stands for."""
    n, a = _normals(T); c = np.clip(np.ceil(a / 30), 5, 3000).astype(int) * (a > .05); t = np.repeat(np.arange(len(T)), c); u = np.random.default_rng(seed).random((len(t), 2)); f = u.sum(1) > 1; u[f] = 1 - u[f]
    X = T[t, 0] + u[:, :1] * (T[t, 1] - T[t, 0]) + u[:, 1:] * (T[t, 2] - T[t, 0]); org = T.min((0, 1)) - 1; lo, hi = ((T.min(1) - .5 - org) / CELL).astype(np.int64), ((T.max(1) + .5 - org) / CELL).astype(np.int64); dim = hi.max(0) + 1; st, ix = _grid(lo, hi, dim); A, h = _find(X, t, T, n, org, dim, st, ix, near, len(X)); return t[A[:, 0]], A[:, 1], h, (a / np.maximum(c, 1))[t[A[:, 0]]], A[:, 0], c

MOVES = ("detail_1", "detail_2"); RANK = dict(detail_1=3, detail_2=3, detail_3=1, caps=2, walls=0, decks=0)
def sink(G, P, I, own, rounds=6):
    """Painted backing in one plane with the cut's own faces, or with more of itself: that quad steps back a hair. Nothing else here can move."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ids = np.nonzero(~np.array([nm in MOVES for _, nm, _ in G])[own])[0]; pic = np.array([nm == "detail_3" for _, nm, _ in G])[own][ids]; F = I[ids]; moved = np.zeros(len(P), bool); log = []
    _, comp = connected_components(coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(P), len(P))), False); comp = comp[F[:, 0]]
    for r in range(rounds):
        T = P[F]; n, ar = _normals(T); size = np.bincount(comp, ar); i, j, h, w, *_ = meet(T, seed=r); k = (pic[i] | pic[j]) & (comp[i] != comp[j]); log.append(int(w[k].sum())); i, j, h = i[k], j[k], h[k]
        mine = pic[i] & (~pic[j] | (size[comp[i]] < size[comp[j]]) | (size[comp[i]] == size[comp[j]]) & (comp[i] < comp[j])); need = np.zeros(comp.max() + 1); np.maximum.at(need, comp[i[mine]], GAP + h[mine])
        if not mine.any(): break
        v, f = np.unique(F, return_index=True); f //= 3; go = need[comp[f]] > 0; P[v[go]] -= n[f[go]] * need[comp[f[go]]][:, None]; moved[v[go]] = True
    print("   backing in one plane with the cut", " > ".join(map(str, log)), "| corners stepped back", int(moved.sum()), flush=True)

def settle(levels, rounds=16, alone=7):
    """levels: [(name, {mesh: dict(P, I, ...)})]. Changes the real faces in place.
    After a few rounds only tight stacks are left: there the smaller face lets go of its neighbours and is lifted clear by itself."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    G = [(lv, nm, g) for lv, out in levels for nm, g in out.items() if nm in RANK and len(g["I"])]; base = np.cumsum([0] + [len(g["P"]) for *_, g in G]); P = np.concatenate([g["P"] for *_, g in G]).astype(np.float64); I = np.concatenate([g["I"] + b for (*_, g), b in zip(G, base)]).astype(np.int64)
    own = np.repeat(np.arange(len(G)), [len(g["I"]) for *_, g in G]); up = np.array([lv != "lower" for lv, *_ in G])[own]; rank = np.array([RANK[nm] for _, nm, _ in G])[own] + 10 * up; free = np.array([nm in MOVES for _, nm, _ in G])[own]
    sink(G, P, I, own)
    grp = np.repeat([2 * (lv != "lower") + (nm in MOVES) + (0 if nm in MOVES else 4 + 8 * i) for i, (lv, nm, _) in enumerate(G)], [len(g["P"]) for *_, g in G]); _, V = np.unique(np.c_[grp, np.round(P * 16)].astype(np.int64), axis=0, return_inverse=True); V = V.ravel(); F = V[I]; nv = V.max() + 1       # corners in one place move together, so nothing tears
    _, comp = connected_components(coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (nv, nv)), False); comp = comp[F[:, 0]]; D = np.zeros((nv, 3)); E = np.zeros((len(I), 3)); live = np.ones(len(I), bool); log = []
    for r in range(rounds):
        ids = np.nonzero(live)[0]; T = (P + D[V])[I[ids]] + E[ids][:, None]; n, ar = _normals(T); i, j, h, w, s, c = meet(T, seed=r)
        a, b = ids[i], ids[j]; same = comp[a] == comp[b]; dn = rank[a] - rank[b]; key = np.minimum(comp[a], comp[b]).astype(np.int64) * nv + np.maximum(comp[a], comp[b]); sg = np.where(comp[a] < comp[b], 1, -1); _, kk = np.unique(key, return_inverse=True)
        mean = np.bincount(kk, h * sg * w) / np.maximum(np.bincount(kk, w), 1e-9); lead = np.where(np.abs(mean) > .04, mean > 0, True)[kk] if len(kk) else np.zeros(0, bool)       # of two pieces alike, the one a little in front stays there
        front = np.where(same, (ar[i] > ar[j]) | (ar[i] == ar[j]) & (a < b), np.where(dn != 0, dn > 0, lead == (sg > 0)))
        # a real face wholly behind others in its plane is never seen: it goes, unless what hides it goes too
        gone = np.zeros(len(ids), bool)
        for _ in range(2): q = ~front & free[a] & ~gone[j]; hit = np.bincount(i[q][np.unique(s[q], return_index=True)[1]] if q.any() else np.zeros(0, int), minlength=len(ids)); last = gone; gone = (hit >= c * .97) & (c > 0)
        gone &= last; live[ids[gone]] = False; k = (~same | (r >= alone)) & (free[a] | free[b]) & ~gone[i] & ~gone[j]; log.append(int(w[k].sum() / 2))
        if not k.any():
            if r >= alone: break
            continue
        i, j, a, b, h, w, front = i[k], j[k], a[k], b[k], h[k], w[k], front[k]; gap = np.where(front, h, -h); mover = np.where(free[a] & (front | ~free[b]), i, j); ahead = np.where(mover == i, front, ~front); way = n[mover] * np.where(ahead, 1, -1)[:, None]; need = GAP - gap
        if r >= alone:
            small = np.where(free[a] & free[b], np.where((ar[i] < ar[j]) | (ar[i] == ar[j]) & (a < b), i, j), np.where(free[a], i, j)); need = GAP - np.where(small == i, h, -h); up_ = np.zeros(len(ids)); np.maximum.at(up_, small, need); E[ids] += n * up_[:, None]; continue
        o = np.argsort(-need, kind="stable"); _, f = np.unique(np.c_[mover, ahead][o], axis=0, return_index=True); o = o[f]; D2 = np.zeros_like(D); _push(D2, F[ids], mover[o], way[o], need[o]); D += D2; l = np.linalg.norm(D, axis=1, keepdims=True); D *= np.minimum(1, MOST / np.maximum(l, 1e-9))
    P = P + D[V]; e = np.cumsum([0] + [len(g["I"]) for *_, g in G]); loose = live & (np.abs(E).max(1) > 0)
    for x, (_, _, g) in enumerate(G):
        k, f = live[e[x]:e[x + 1]], np.nonzero(loose[e[x]:e[x + 1]])[0]; v = g["I"][f].ravel(); own_ = g["I"].copy(); own_[f] = len(g["P"]) + np.arange(len(v)).reshape(-1, 3); q = P[base[x]:base[x + 1]]; g["P"] = np.concatenate([q, q[v] + np.repeat(E[e[x]:e[x + 1]][f], 3, 0)]).astype(np.float32)
        for c in ("N", "C", "UV"):
            if g.get(c) is not None: g[c] = np.concatenate([g[c], g[c][v]])
        g["I"] = own_[k]
    print("   apart: shared planes", " > ".join(map(str, log)), "| corners moved", int((np.abs(D).max(1) > 0).sum()), "most", round(float(np.linalg.norm(D, axis=1).max()), 2), "| lifted alone", int(loose.sum()), "most", round(float(np.linalg.norm(E, axis=1).max()), 2), "| hidden faces dropped", int((~live).sum()), flush=True)
