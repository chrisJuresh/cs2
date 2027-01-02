"""The top-down picture of a map, drawn from the full materials at every picture point: floors, the marks laid over them,
low plants growing on them, and the bed seen through water."""
import numpy as np
from load import flat, normals
from material import TEX, enc, lin, mix
CHUNK = 1 << 18

def points(S, z, t, W, lod):
    """Colour and alpha at corner weights W (n, 3) of the soup triangles t (n). All of one material per call is fastest, so the work is sorted."""
    out = np.empty((len(t), 4), np.float32); M = z["M"][t]; o = np.argsort(M, kind="stable"); m, c = np.unique(M[o], return_index=True); c = np.r_[c, len(o)]
    for k, mi in enumerate(m):
        for s in range(c[k], c[k + 1], CHUNK):
            i = o[s:min(s + CHUNK, c[k + 1])]; q = t[i]; w = W[i].astype(np.float32); at = lambda a: np.einsum("nk,nkc->nc", w, a[q].astype(np.float32)); N = normals(z["P"][q]); out[i] = S.shade(int(mi), at(z["U"]), at(z["U2"]), flat(at(z["P"]), N), at(z["B"]) / 255, at(z["V"]) / 255, N, lod[i])
        S.forget(24)
    return out

def density(z, t, area):
    """Texture points of the small copies per unit of area."""
    U = z["U"][t]; e, f = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; return np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) / 2 * TEX * TEX / np.maximum(area, 1e-6)

def within(z, t, x, y):
    """Corner weights of the points x, y in the soup triangles t seen from above, and twice the area of each triangle."""
    P = z["P"][t]; a, b, c = P[:, 0], P[:, 1], P[:, 2]; D = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]); D = np.where(np.abs(D) < 1e-4, 1e-4, D)
    u = np.clip(((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / D, 0, 1); v = np.clip(((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / D, 0, 1 - u); return np.stack([1 - u - v, u, v], 1), np.abs(D)

def picture(S, z, ids, X0, Y0, px):
    """ids: soup triangle per picture point, -1 for none. Returns (h, w, 4), linear."""
    h, w = ids.shape; out = np.zeros((h * w, 4), np.float32); f = np.nonzero(ids.ravel() >= 0)[0]
    for s in range(0, len(f), 4 * CHUNK):
        g = f[s:s + 4 * CHUNK]; t = ids.ravel()[g]; W, D = within(z, t, X0 + (g % w + .5) * px, Y0 + (g // w + .5) * px); out[g] = points(S, z, t, W, .5 * np.log2(np.maximum(density(z, t, D / 2) * px * px, 1e-3)))
    return out.reshape(h, w, 4)

def waters(S, z, mi, k, ids, out, deep, X0, Y0, px):
    """Water of one material where k: the picture of its bed turns into what one sees from above. ids: the water's own soup triangles."""
    j, i = np.nonzero(k); bed, d = out[k], deep[k]; r = np.empty_like(bed)
    for s in range(0, len(i), 4 * CHUNK): q = slice(s, s + 4 * CHUNK); x, y = X0 + (i[q] + .5) * px, Y0 + (j[q] + .5) * px; t = ids[k][q]; W, _ = within(z, t, x, y); r[q] = S.afloat(mi, np.c_[x, y].astype(np.float32), np.einsum("nk,nkc->nc", W, z["B"][t].astype(np.float32)) / 255, bed[q], d[q], px)
    out[k] = r

def over(out, c, mode, mask):
    """Lay marks over the picture the way the game mixes them: plain, doubled, added or multiplied. A doubled picture is read as it is stored: its middle grey changes nothing."""
    o = out[mask]; c = c[mask]; md = mode[mask]; a = c[:, 3:]; c = c[:, :3]; out[mask] = np.select([(md == 3)[:, None], (md == 4)[:, None], (md == 5)[:, None]], [o * mix(1., 2 * enc(np.clip(c, 0, 1)), a), o + c * a, o * mix(1., c, a)], o * (1 - a) + c * a)

def plants(S, z, t, out, ZB, X0, Y0, px, tall=56., seed=3):
    """Grass, weeds and fallen leaves as seen from above, drawn as scattered points of their leaves. Only what grows low enough to belong to the ground."""
    h, w = ZB.shape; best = np.full(h * w, -1e9, np.float32); col = np.zeros((h * w, 3), np.float32); P = z["P"][t]; ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2; n = np.clip(np.ceil(ar / (px * px) * 1.5), 1, 4000).astype(int); rng = np.random.default_rng(seed); cs = np.r_[0, np.cumsum(n)]; i = 0; got = 0
    while i < len(t):
        j = max(i + 1, int(np.searchsorted(cs, cs[i] + 4 * CHUNK))); j = min(j, len(t)); r = np.repeat(np.arange(i, j), n[i:j]); q = rng.random((len(r), 2), np.float32); f = q.sum(1) > 1; q[f] = 1 - q[f]; W = np.c_[1 - q.sum(1), q]; X = np.einsum("nk,nkc->nc", W, P[r]); gx = np.floor((X[:, 0] - X0) / px).astype(int); gy = np.floor((X[:, 1] - Y0) / px).astype(int)
        k = (gx >= 0) & (gy >= 0) & (gx < w) & (gy < h); g = np.where(k, gy * w + gx, 0); zb = ZB.ravel()[g]; k &= (X[:, 2] > zb - 3) & (X[:, 2] < zb + tall); r, W, g, zz = r[k], W[k], g[k], X[k, 2]; i = j
        if not len(r): continue
        c = points(S, z, t[r], W, .5 * np.log2(np.maximum(density(z, t[r], ar[r]) * px * px, 1e-3))); k = c[:, 3] > .42; c, g, zz = c[k], g[k], zz[k]; o = np.argsort(zz); c, g, zz = c[o], g[o], zz[o]; k = zz > best[g]; best[g[k]] = zz[k]; col[g[k]] = c[k, :3]; got += int(k.sum())
    m = best > -1e8; o = out.reshape(-1, 3); o[m] = o[m] * .12 + col[m] * .88; return float(m.sum() / max((ZB > -1e8).sum(), 1))
