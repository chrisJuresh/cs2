"""Compiled helpers: exact clipping of triangles against plan lines and cut planes, and a top-down textured rasteriser."""
import numpy as np
from numba import njit, prange

@njit(cache=True)
def bucket(seg, x0, y0, nb, bs):
    cnt = np.zeros(nb * nb + 1, np.int64)
    for ps in range(2):
        if ps == 1:
            st = np.zeros(nb * nb + 1, np.int64)
            for i in range(nb * nb): st[i + 1] = st[i] + cnt[i]
            out = np.zeros(st[-1], np.int32); pos = st.copy()
        for k in range(len(seg)):
            i0 = max(0, int((min(seg[k, 0], seg[k, 2]) - x0) // bs)); i1 = min(nb - 1, int((max(seg[k, 0], seg[k, 2]) - x0) // bs))
            j0 = max(0, int((min(seg[k, 1], seg[k, 3]) - y0) // bs)); j1 = min(nb - 1, int((max(seg[k, 1], seg[k, 3]) - y0) // bs))
            for j in range(j0, j1 + 1):
                for i in range(i0, i1 + 1):
                    if ps == 0: cnt[j * nb + i] += 1
                    else: out[pos[j * nb + i]] = k; pos[j * nb + i] += 1
    return st, out

@njit(cache=True)
def split(poly, n, a, b, c, A, B):
    """Split a convex polygon (rows x y z u v) by a x + b y = c. Returns sizes."""
    na = nb = 0
    for i in range(n):
        p = poly[i]; q = poly[(i + 1) % n]; dp = a * p[0] + b * p[1] - c; dq = a * q[0] + b * q[1] - c
        if dp >= 0: A[na] = p; na += 1
        if dp <= 0: B[nb] = p; nb += 1
        if (dp > 0 and dq < 0) or (dp < 0 and dq > 0):
            r = p + (q - p) * (dp / (dp - dq)); A[na] = r; na += 1; B[nb] = r; nb += 1
    return na, nb

@njit(cache=True)
def clipz(poly, n, z, A):
    na = 0
    for i in range(n):
        p = poly[i]; q = poly[(i + 1) % n]
        if p[2] <= z: A[na] = p; na += 1
        if (p[2] < z and q[2] > z) or (p[2] > z and q[2] < z): A[na] = p + (q - p) * ((z - p[2]) / (q[2] - p[2])); na += 1
    return na

@njit(cache=True)
def run(P, U, whole, seg, st, idx, x0, y0, nb, bs, cutr, cell, cutmin, cap):
    """cutr: raster of cut heights, -1e9 where nothing is kept. whole: triangles never cut in height."""
    o = np.empty((cap, 3, 5), np.float32); src = np.empty(cap, np.int32); no = 0; n = cutr.shape[0]
    stamp = np.full(len(seg), -1, np.int64); MX = 400; MV = 24; S = np.empty((MX, MV, 5)); SN = np.zeros(MX, np.int64); A = np.empty((MV + 4, 5)); B = np.empty((MV + 4, 5))
    for t in range(len(P)):
        x1 = min(P[t, 0, 0], P[t, 1, 0], P[t, 2, 0]); x2 = max(P[t, 0, 0], P[t, 1, 0], P[t, 2, 0]); y1 = min(P[t, 0, 1], P[t, 1, 1], P[t, 2, 1]); y2 = max(P[t, 0, 1], P[t, 1, 1], P[t, 2, 1])
        i0 = max(0, int((x1 - x0) // bs)); i1 = min(nb - 1, int((x2 - x0) // bs)); j0 = max(0, int((y1 - y0) // bs)); j1 = min(nb - 1, int((y2 - y0) // bs))
        for v in range(3):
            for k in range(3): S[0, v, k] = P[t, v, k]
            S[0, v, 3] = U[t, v, 0]; S[0, v, 4] = U[t, v, 1]
        SN[0] = 3; m = 1
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                for e in range(st[j * nb + i], st[j * nb + i + 1]):
                    s = idx[e]
                    if stamp[s] == t: continue
                    stamp[s] = t; ax, ay, bx, by = seg[s, 0], seg[s, 1], seg[s, 2], seg[s, 3]
                    if max(ax, bx) < x1 or min(ax, bx) > x2 or max(ay, by) < y1 or min(ay, by) > y2: continue
                    L = np.sqrt((bx - ax) ** 2 + (by - ay) ** 2)
                    if L < 1e-6: continue
                    dx = (bx - ax) / L; dy = (by - ay) / L; a = -dy; b = dx; c = a * ax + b * ay; m0 = m
                    for q in range(m0):
                        k = SN[q]; lo = 1e18; hi = -1e18; mn = 1e18; mxx = -1e18
                        for v in range(k):
                            d = a * S[q, v, 0] + b * S[q, v, 1] - c; mn = min(mn, d); mxx = max(mxx, d)
                        if mn > -.02 or mxx < .02 or k > MV - 3 or m >= MX: continue
                        for v in range(k):
                            w = (v + 1) % k; d = a * S[q, v, 0] + b * S[q, v, 1] - c; d2 = a * S[q, w, 0] + b * S[q, w, 1] - c
                            if (d <= 0) != (d2 <= 0):
                                f = d / (d - d2); px = S[q, v, 0] + f * (S[q, w, 0] - S[q, v, 0]); py = S[q, v, 1] + f * (S[q, w, 1] - S[q, v, 1]); r = (px - ax) * dx + (py - ay) * dy; lo = min(lo, r); hi = max(hi, r)
                        if hi < .01 or lo > L - .01: continue
                        na, nbb = split(S[q], k, a, b, c, A, B)
                        if na < 3 or nbb < 3: continue
                        for v in range(na): S[q, v] = A[v]
                        SN[q] = na
                        for v in range(nbb): S[m, v] = B[v]
                        SN[m] = nbb; m += 1
        for q in range(m):
            k = SN[q]; cx = cy = 0.; mz = 1e18; xz = -1e18
            for v in range(k): cx += S[q, v, 0]; cy += S[q, v, 1]; mz = min(mz, S[q, v, 2]); xz = max(xz, S[q, v, 2])
            i = int((cx / k - x0) // cell); j = int((cy / k - y0) // cell)
            if i < 0 or j < 0 or i >= n or j >= n: continue
            z = cutr[j, i]
            if z < -1e8: continue
            if not whole[t]:
                if mz >= z: continue
                if xz > z:
                    k = clipz(S[q], k, z, A)
                    if k < 3: continue
                    for v in range(k): S[q, v] = A[v]
            for v in range(1, k - 1):
                if no >= cap: return o, src, -1
                o[no, 0] = S[q, 0].astype(np.float32); o[no, 1] = S[q, v].astype(np.float32); o[no, 2] = S[q, v + 1].astype(np.float32); src[no] = t; no += 1
    return o[:no], src[:no], no

@njit(cache=True)
def top(P, Z, I, x0, y0, px, off, only):
    """Height buffer from above. P in game units, row 0 = south."""
    h, w = Z.shape
    for t in range(len(P)):
        if not only[t]: continue
        ax, ay, az = P[t, 0]; bx, by, bz = P[t, 1]; cx, cy, cz = P[t, 2]; D = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(D) < 1e-4: continue
        i0 = max(0, int(np.ceil((min(ax, bx, cx) - x0) / px - .5))); i1 = min(w - 1, int(np.floor((max(ax, bx, cx) - x0) / px - .5))); j0 = max(0, int(np.ceil((min(ay, by, cy) - y0) / px - .5))); j1 = min(h - 1, int(np.floor((max(ay, by, cy) - y0) / px - .5)))
        for j in range(j0, j1 + 1):
            y = y0 + (j + .5) * px
            for i in range(i0, i1 + 1):
                x = x0 + (i + .5) * px; u = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / D; v = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / D
                if u < -1e-5 or v < -1e-5 or u + v > 1.00001: continue
                z = az + u * (bz - az) + v * (cz - az) + off[t]
                if z > Z[j, i]: Z[j, i] = z; I[j, i] = t

@njit(cache=True)
def bilin(T, base, sz, u, v, o):
    x = (u - np.floor(u)) * sz - .5; y = (v - np.floor(v)) * sz - .5; i = int(np.floor(x)); j = int(np.floor(y)); fx = x - i; fy = y - j
    for k in range(4): o[k] = 0
    for dj in range(2):
        for di in range(2):
            w = (fx if di else 1 - fx) * (fy if dj else 1 - fy); q = base + ((j + dj) % sz) * sz + (i + di) % sz
            for k in range(4): o[k] += w * T[q, k]

@njit(cache=True, parallel=True)
def shade(P, U, M, F, I, Z, tex, lodbase, texid, x0, y0, px, out, blend, zb):
    """Fill out (h w 3, linear) from the texture of the owning triangle; with blend, lay over by alpha where within reach of zb."""
    h, w = I.shape
    for j in prange(h):
        c = np.empty(4); c2 = np.empty(4)
        for i in range(w):
            t = I[j, i]
            if t < 0: continue
            if blend and abs(Z[j, i] - zb[j, i]) > 12: continue
            ax, ay = P[t, 0, 0], P[t, 0, 1]; bx, by = P[t, 1, 0], P[t, 1, 1]; cx, cy = P[t, 2, 0], P[t, 2, 1]; D = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            x = x0 + (i + .5) * px; y = y0 + (j + .5) * px; u = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / D; v = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / D; a = 1 - u - v; m = M[t]
            if texid[m] < 0: c[0] = c[1] = c[2] = .5; c[3] = 1
            else:
                s = a * U[t, 0, 0] + u * U[t, 1, 0] + v * U[t, 2, 0]; r = a * U[t, 0, 1] + u * U[t, 1, 1] + v * U[t, 2, 1]
                du = abs((U[t, 1, 0] - U[t, 0, 0]) * (U[t, 2, 1] - U[t, 0, 1]) - (U[t, 2, 0] - U[t, 0, 0]) * (U[t, 1, 1] - U[t, 0, 1])) / abs(D); f = np.sqrt(du) * px * 256
                l = min(6., max(0., np.log2(max(f, 1e-6)))); l0 = int(l); fl = l - l0; b = texid[m]
                bilin(tex, lodbase[b, l0], 256 >> l0, s, r, c)
                if fl > .05: 
                    bilin(tex, lodbase[b, l0 + 1], 256 >> (l0 + 1), s, r, c2)
                    for k in range(4): c[k] = c[k] * (1 - fl) + c2[k] * fl
            if blend:
                for k in range(3): out[j, i, k] = out[j, i, k] * (1 - c[3]) + c[k] * F[m, k] * c[3]
            else:
                for k in range(3): out[j, i, k] = c[k] * F[m, k]
