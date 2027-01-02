"""Simplify, colour-grade, bake ambient occlusion and pack models/<map>.js."""
import re, json, os, pickle, subprocess, sys, time
import cv2, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from shapely import contains_xy
from common import *
from config import cfg
from plan import Grid
from cut import scene, normals, hemi, components
from apart import settle
NODE = "node"; T2 = 2048

def srgb(a): a = np.clip(a, 0, 1); return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
LUM = np.array([.2126, .7152, .0722])
def grade(c, gain, sat):
    """Brighten and hold back the highlights by lightness alone, so every colour keeps its hue. Faint colours (moss, sand) gain a little
    strength and strong ones (red tiles, paint) lose some, so a map shows its colours and the markers still stand out."""
    c = np.maximum(c * gain, 1e-4); l = (c @ LUM)[..., None]; L = np.clip(l / (1 + np.maximum(l - .5, 0) * .8), .045, .8); v = np.clip(1 - c.min(-1, keepdims=True) / c.max(-1, keepdims=True), 0, 1); c = L + (c * L / l - L) * (sat - .5 * np.clip((v - .35) / .55, 0, 1)); top = c.max(-1, keepdims=True); d = np.minimum(1, .82 / top) ** .7; c = c * d; L = L * d; top = top * d; k = np.clip((.9 - L) / np.maximum(top - L, 1e-6), 0, 1); return np.maximum(L + (c - L) * k, .02)

def weld(P, *keys):
    """Triangle corners to an index buffer. Corners merge where position and keys agree."""
    k = np.concatenate([np.round(P.reshape(-1, 3) * 16)] + [np.asarray(a).reshape(len(P) * 3, -1) for a in keys], 1).astype(np.int64); k = np.ascontiguousarray(k)
    _, first, inv = np.unique(k.view(np.dtype((np.void, k.dtype.itemsize * k.shape[1]))).ravel(), return_index=True, return_inverse=True); return first, inv.reshape(-1, 3)

def simplify(P, C, cls, target, err, tag):
    q = np.round(srgb(C) * 16); first, F = weld(P, np.repeat(q, 3, 0), np.repeat(cls, 3)); F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    V = P.reshape(-1, 3)[first].astype(np.float32); A = srgb(np.repeat(C, 3, 0)[first]).astype(np.float32); f = f"{WORK}/simp_{tag}"
    np.c_[V, A].astype(np.float32).tofile(f + ".v"); F.astype(np.uint32).tofile(f + ".i"); np.repeat(cls, 3)[first].astype(np.uint8).tofile(f + ".c"); json.dump(dict(nv=len(V), ni=F.size, target=int(target), err=err), open(f + ".json", "w"))
    subprocess.run([NODE, f"{HERE}/simplify.mjs", f], check=True); I = np.fromfile(f + ".o", np.uint32).reshape(-1, 3)
    for e in (".v", ".i", ".o", ".c", ".json"): os.remove(f + e)
    return V[I], np.repeat(C, 3, 0)[first][I], np.repeat(cls, 3)[first][I[:, 0]]

def refine(P, C, longest):
    """Split long edges so baked shade has corners to live on. The rule depends on the edge only, so no cracks open."""
    for r in range(6):
        L = np.linalg.norm(P[:, [1, 2, 0]] - P, axis=2); mx = L.max(1, keepdims=True); s = (L > longest) & (L >= mx * .999); go = s.any(1)
        if not go.any(): break
        # longest-edge bisection, then neighbours follow because they test the same edge in the next round
        i = np.nonzero(go)[0]; e = s[i].argmax(1); a, b, c = P[i, e], P[i, (e + 1) % 3], P[i, (e + 2) % 3]; m = (a + b) / 2
        P = np.concatenate([P[~go], np.stack([a, m, c], 1), np.stack([m, b, c], 1)]); C = np.concatenate([C[~go], C[i], C[i]])
    return P, C

def crease(P, deg=38):
    """Corner normals, smooth across edges flatter than deg."""
    n, a = normals(P); first, F = weld(P); c = np.cos(np.radians(deg)); co = F.ravel(); tri = np.repeat(np.arange(len(P)), 3); o = np.argsort(co, kind="stable"); st = np.r_[np.searchsorted(co[o], np.arange(co.max() + 2))]; N = np.repeat(n[:, None], 3, 1).reshape(-1, 3).copy(); cnt = np.diff(st)
    for m in np.unique(cnt):
        if m < 2: continue
        g = np.nonzero(cnt == m)[0]
        for s in range(0, len(g), 200000 // m + 1):
            gg = g[s:s + 200000 // m + 1]; ix = o[st[gg][:, None] + np.arange(m)]; t = tri[ix]; nn = n[t]; w = (np.einsum("gik,gjk->gij", nn, nn) > c) * np.minimum(a[t], 4000)[:, None, :]; r = np.einsum("gij,gjk->gik", w, nn); N[ix] = r / np.maximum(np.linalg.norm(r, axis=2, keepdims=True), 1e-9)
    return N.reshape(-1, 3, 3)

def occl(S, O, N, n, rng, chunk=400000):
    """Share of the sky dome seen, cosine weighted. O origins, N normals."""
    base = hemi(n, 3); acc = np.zeros(len(O)); wt = np.zeros(len(O))
    for d in base:
        dd = np.broadcast_to(d, N.shape); w = np.maximum((N * dd).sum(1), 0); i = np.nonzero(w > .02)[0]
        if len(i): h = S.run(O[i], np.ascontiguousarray(dd[i]), query="OCCLUDED"); acc[i] += w[i] * (h < 0)
        wt += w
    wt = np.maximum(wt, n * .25); return acc / wt

def soften(P, N, a, r=44):
    """Blend shade between close corners that face the same way."""
    q = np.c_[P, N * 90].astype(np.float32); k = np.round(np.c_[P, N * 6]).astype(np.int64); _, f, g = np.unique(np.ascontiguousarray(k).view(np.dtype((np.void, 48))).ravel(), return_index=True, return_inverse=True); m = np.bincount(g, a) / np.bincount(g); u = q[f]
    d, i = cKDTree(u).query(u, k=min(14, len(u)), distance_upper_bound=r, workers=5); ok = np.isfinite(d); i = np.where(ok, i, 0); w = ok * np.exp(-(np.where(ok, d, 0) / (r * .5)) ** 2); return ((m[i] * w).sum(1) / w.sum(1))[g]

def mend(P, C, cls, Q, QC, ZB, rgb, frame, F, R, G, op, g=16):
    """Simplifying can drop loose floor pieces. Lay small quads where the floor is now open, also beneath trains and cars."""
    X0, Y0, side = frame; n4 = ZB.shape[0]; h = 4; n = int(side // g); k = g // h; a = (np.arange(n * k) + .5) * h; xx, yy = np.meshgrid(X0 + a, Y0 + a); z0 = ZB[((yy - Y0) / side * n4).astype(int), ((xx - X0) / side * n4).astype(int)]
    gi, gj = G.ij(xx, yy); near = ndi.minimum_filter(np.where(R, F, 1e5), 61); S0, S1 = scene(Q.astype(np.float32)), scene(np.where((normals(P)[0][:, 2] > .02)[:, None, None], P, P[:, :1]).astype(np.float32)); nq, np_ = normals(Q)[0][:, 2], normals(P)[0][:, 2]; T, CT, cT = [], [], []      # back sides are not drawn: squeeze them to nothing
    for f in (F, near):
        jj, ii = np.nonzero((R & ((f is near) | (F < near + 60)))[gj, gi]); fz = f[gj[jj, ii], gi[jj, ii]]; o = np.c_[xx[jj, ii], yy[jj, ii], fz + 30].astype(np.float32); d = np.tile(np.array([0, 0, -1], np.float32), (len(o), 1)); r0 = S0.run(o, d, output=True); r1 = S1.run(o, d, output=True)
        t0, t1 = r0["primID"], r1["primID"]; ok = (t0 >= 0) & (r0["tfar"] < 220) & (nq[np.maximum(t0, 0)] > .5); bad = ok & ((t1 < 0) | (r1["tfar"] > r0["tfar"] + 14) | (np_[np.maximum(t1, 0)] < 0)); z = o[:, 2] - r0["tfar"]
        hole = np.zeros(xx.shape, bool); hole[jj[bad], ii[bad]] = True; zz = np.full(xx.shape, np.nan); zz[jj[bad], ii[bad]] = z[bad]; tt = np.full(xx.shape, -1); tt[jj[bad], ii[bad]] = t0[bad]; cell = lambda a: a.reshape(n, k, n, k).transpose(0, 2, 1, 3).reshape(n, n, -1); J, I = np.nonzero(cell(hole).any(2))
        if not len(J): continue
        c_ = cell(zz)[J, I]; v = np.nanmedian(np.where(c_ > np.nanmax(c_, 1, keepdims=True) - 14, c_, np.nan), 1); top = np.median(cell(z0)[J, I], 1); hid = top > v + 20; v = v - .6; s = np.zeros((n + 1, n + 1)); w = np.zeros((n + 1, n + 1))
        for dj in (0, 1):
            for di in (0, 1): np.add.at(s, (J + dj, I + di), v); np.add.at(w, (J + dj, I + di), 1)
        s /= np.maximum(w, 1); p = lambda dj, di: np.c_[X0 + (I + di) * g, Y0 + (J + dj) * g, np.where(np.abs(s[J + dj, I + di] - v) < 12, s[J + dj, I + di], v)]; a_, b_, c_, d_ = p(0, 0), p(0, 1), p(1, 1), p(1, 0)
        q = lambda x: ((x + .5) * g / side * len(rgb)).astype(int); col = np.where(hid[:, None], QC[cell(tt)[J, I].max(1)], rgb[q(J), q(I)]); new = np.concatenate([np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1)]).astype(P.dtype)
        T.append(new); CT.append(np.repeat(np.tile(col, (2, 1))[:, None], 3, 1)); cT.append(np.tile(~hid, 2).astype(cls.dtype)); print("   mended", len(J), "open floor cells,", int(hid.sum()), "of them under props", flush=True); S1 = scene(np.concatenate([P, *T]).astype(np.float32)); np_ = np.r_[np_, np.ones(len(new))]
    # nothing at all below, mostly under trains, in pits or between planks: something dark, so the studio never shows through a floor. Back sides are not drawn, so they do not count
    up = lambda A: A[normals(A)[0][:, 2] > .02].astype(np.float32); S1, SQ = scene(up(np.concatenate([P, *T]))), scene(up(Q)); q = (np.arange(n) + .5) * g; xx, yy = np.meshgrid(X0 + q, Y0 + q); gi, gj = G.ij(xx, yy); J, I = np.nonzero((R & (F < 1e5))[gj, gi])
    if len(J):
        v, zt = near[gj[J, I], gi[J, I]], F[gj[J, I], gi[J, I]] + 30; w = (np.arange(k) + .5) * h - g / 2; wy, wx = [a.ravel() for a in np.meshgrid(w, w, indexing="ij")]; o = np.c_[(xx[J, I][:, None] + wx).ravel(), (yy[J, I][:, None] + wy).ravel(), np.repeat(zt, k * k)].astype(np.float32); d = np.tile(np.array([0, 0, -1], np.float32), (len(o), 1))
        r = SQ.run(o, d, output=True); z = np.where((r["primID"] >= 0) & (r["tfar"] < 220), o[:, 2] - r["tfar"], 1e9).reshape(-1, k * k).min(1); low = np.full((n, n), 1e9); low[J, I] = np.where(z < 1e8, z, v) - 2.; r = S1.run(o, d, output=True); u = np.zeros((n, n)); u[J, I] = ((r["primID"] < 0) | (o[:, 2] - r["tfar"] < np.repeat(low[J, I] - 46, k * k))).reshape(-1, k * k).mean(1)
        on = np.zeros((n, n), bool); on[J, I] = True; J, I = np.nonzero(ndi.binary_dilation(u > 0, np.ones((3, 3))) & on); v = low[J, I]; u = u[J, I]        # a cell further, for a slanted view
        if len(J):
            p = lambda dj, di: np.c_[X0 + (I + di) * g, Y0 + (J + dj) * g, v]; a_, b_, c_, d_ = p(0, 0), p(0, 1), p(1, 1), p(1, 0); new = np.concatenate([np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1)]).astype(P.dtype); fl = (cls == 1); col = np.median(C[fl].reshape(-1, 3), 0) * .8
            side_ = []      # and a side down every step between two such cells, facing the lower one
            for dj, di, e0, e1 in ((0, 1, (0, 1), (1, 1)), (0, -1, (1, 0), (0, 0)), (1, 0, (1, 1), (1, 0)), (-1, 0, (0, 0), (0, 1))):
                h2 = np.pad(low, 1, constant_values=1e9)[J + 1 + dj, I + 1 + di]; e = (h2 < 1e8) & (h2 > v + 8); b0, b1 = p(*e0)[e], p(*e1)[e]; t0, t1 = b0.copy(), b1.copy(); t0[:, 2] = t1[:, 2] = h2[e]; side_ += [np.stack([b0, t1, b1], 1), np.stack([b0, t0, t1], 1)]
            side_ = np.concatenate(side_).astype(P.dtype); shade_ = np.r_[np.tile(np.where(u > .9, 1., .4), 2), np.full(len(side_), .4)]; new = np.concatenate([new, side_])
            T.append(new); CT.append(np.broadcast_to(col * shade_[:, None, None], new.shape)); cT.append(np.zeros(len(new), cls.dtype)); print("   sheet under", len(J), "cells,", len(side_), "sides", flush=True)
    if not T: return P, C, cls
    T, CT, cT = np.concatenate(T), np.concatenate([np.broadcast_to(c, t.shape) for c, t in zip(CT, T)]), np.concatenate(cT); k = contains_xy(op.buffer(3), T[..., 0].ravel(), T[..., 1].ravel()).reshape(-1, 3).all(1)      # never out through a thin wall
    return np.concatenate([P, T[k]]), np.concatenate([C, CT[k]]).astype(C.dtype), np.concatenate([cls, cT[k]])

def true_normals(P, N, Q, r=16.):
    """Corner normals from the surface before simplifying, so a flat wall stays flat however its few triangles lie."""
    n, a = normals(Q); k = np.clip(np.ceil(a / 100), 1, 400).astype(int); t = np.repeat(np.arange(len(Q)), k); rng = np.random.default_rng(1); u, v = rng.random(len(t)), rng.random(len(t)); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]
    at = Q[t, 0] + u[:, None] * (Q[t, 1] - Q[t, 0]) + v[:, None] * (Q[t, 2] - Q[t, 0]); d, i = cKDTree(at).query(P.reshape(-1, 3), k=32, distance_upper_bound=r, workers=3); hit = i < len(at); i = np.where(hit, i, 0)
    fn = np.repeat(normals(P)[0], 3, 0); ns = n[t][i]; w = hit * (a / k)[t][i] * np.exp(-(np.where(hit, d, 0) / (r / 2)) ** 2) * ((ns * fn[:, None]).sum(2) > .6); s = (ns * w[..., None]).sum(1); l = np.linalg.norm(s, axis=1)
    return np.where((l > 1e-6)[:, None], s / np.maximum(l, 1e-9)[:, None], N.reshape(-1, 3)).reshape(N.shape)

def backing(f, shade, cell=64):
    """The painted backing as a grid fine enough to carry shade."""
    P, U = [], []
    for (ax, ay, bx, by, lo, hi), (u0, v0, u1, v1) in zip(f["quad"], f["uv"]):
        nx, ny = int(np.ceil(np.hypot(bx - ax, by - ay) / cell)), int(np.ceil((hi - lo) / cell)); i, j = [a.ravel() for a in np.meshgrid(np.arange(nx), np.arange(ny))]; at = lambda x, y: (np.stack([ax + (bx - ax) * x, ay + (by - ay) * x, lo + (hi - lo) * y], 1), np.stack([u0 + (u1 - u0) * x, v1 + (v0 - v1) * y], 1)); (a, ua), (b, ub), (c, uc), (d, ud) = [at((i + x) / nx, (j + y) / ny) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
        P += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]; U += [np.stack([ua, ub, uc], 1), np.stack([ua, uc, ud], 1)]
    P, U = np.concatenate(P), np.concatenate(U); N = np.repeat(normals(P)[0][:, None], 3, 1); A = shade(P, N); first, F = weld(P, np.round(N * 12), np.round(U * 8192)); k = F.ravel(); a = np.bincount(k, A.ravel()) / np.bincount(k)
    return dict(P=P.reshape(-1, 3)[first], N=N.reshape(-1, 3)[first], C=np.c_[np.ones((len(first), 3)), a], I=F, UV=U.reshape(-1, 2)[first], tex=True)

def main(m, lvs):
    c = cfg(m); parts = []; t0 = time.time(); rng = np.random.default_rng(0); budget = int(os.environ.get("TRIS") or c.get("tris", 80000)); Z = {lv: np.load(f"{WORK}/cut_{m}_{lv}.npz") for lv in lvs}; tot = sum(len(z["Q"]) for z in Z.values()); lo = np.array([1e9] * 3); hi = -lo
    for lv in lvs:
        z = Z[lv]; Q, C, wet = z["Q"], z["C"], z["wet"]; WQ = Q[wet & (np.abs(normals(Q)[0][:, 2]) > .5)]; light_ = np.isin(z["M"], [i for i, n in enumerate(json.load(open(f"{WORK}/mats_{m}.json"))) if re.search(c["sway"], n["name"])]) & ~wet if c.get("sway") else np.zeros(len(Q), bool); SQ, SC = Q[light_], C[light_]; wet = wet | light_; Q, C = Q[~wet], C[~wet]; X0, Y0, side = z["frame"]; ZB = z["Z4"]; have = z["have"]; caps, walls, decks, inside = z["caps"], None, z["decks"], z["inside"]; face = np.load(f"{WORK}/facing_{m}_{lv}.npz"); walls = face["walls"]; n4 = ZB.shape[0]
        rgb = z["rgb"].astype(np.float64); lum = (rgb[have] * [.2126, .7152, .0722]).sum(1); med = np.median(lum)
        # dark maps are lifted to a readable lightness, but stay darker than the bright ones
        gain = c.get("gain") or float(np.clip(min(c.get("mid", .37) * (med / .25) ** .35 / med, .74 / np.percentile(lum, 92)), .7, 4)); sat = c.get("sat", 1.25)
        rgb = grade(rgb, gain, sat); C = grade(C.astype(np.float64), gain, sat); SC = grade(SC.astype(np.float64), gain, sat)
        # which triangles own the texture beneath them
        nn, _ = normals(Q); own = np.zeros(len(Q)); bs = [(1/3, 1/3, 1/3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.45, .45, .1), (.1, .45, .45), (.45, .1, .45)]
        for b in bs: p = np.einsum("k,tkc->tc", np.array(b), Q); i = np.clip(((p[:, 0] - X0) / side * n4).astype(int), 0, n4 - 1); j = np.clip(((p[:, 1] - Y0) / side * n4).astype(int), 0, n4 - 1); own += np.abs(ZB[j, i] - p[:, 2]) < 2.5
        cls = ((nn[:, 2] > .55) & (own >= 4)).astype(int)
        C0 = C; P, C, cls = simplify(Q, C, cls, budget * len(Q) / tot, c.get("err", 1.2), f"{m}_{lv}"); print(" ", m, lv, "simplified", len(Q), "->", len(P), f"{time.time()-t0:.0f}s gain {gain:.2f}", flush=True)
        # water keeps its own flat pieces (class 2), so the viewer can draw it as water
        P = np.concatenate([P, WQ.astype(P.dtype)]); C = np.concatenate([C, np.full(WQ.shape, .3, C.dtype)]); cls = np.r_[cls, np.full(len(WQ), 2, cls.dtype)]; Q = np.concatenate([Q, WQ]); C0 = np.concatenate([C0, np.full((len(WQ), 3), .3)])
        pl = pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb")); P, C, cls = mend(P, C, cls, Q, C0, ZB, rgb, z["frame"], pl["F"], pl["R"], Grid(pl["ov"]), pickle.load(open(f"{WORK}/final_{m}_{lv}.pkl", "rb"))["open"])
        solid_ = z["walls"]; S = scene(np.concatenate([P, caps, solid_, inside, decks]).astype(np.float32)); S0 = scene(np.concatenate([Q, caps, solid_, inside, decks]).astype(np.float32)); N = crease(P)
        # sky share on the floors, kept in the texture
        A2 = 1024; k = n4 // A2; zz = ZB.reshape(A2, k, A2, k).max((1, 3)); jj, ii = np.nonzero(zz > -1e8); px = side / A2
        gx = np.zeros_like(zz); fill = np.where(zz > -1e8, zz, np.nan); dx = (np.roll(fill, -1, 1) - np.roll(fill, 1, 1)) / (2 * px); dy = (np.roll(fill, -1, 0) - np.roll(fill, 1, 0)) / (2 * px); bad = ~(np.abs(dx) < .8) | ~(np.abs(dy) < .8); dx = np.where(bad, 0, dx); dy = np.where(bad, 0, dy)
        nv = np.stack([-dx, -dy, np.ones_like(dx)], 2)[jj, ii]; nv /= np.linalg.norm(nv, axis=1, keepdims=True); O = np.c_[X0 + (ii + .5) * px, Y0 + (jj + .5) * px, zz[jj, ii] + 1.2].astype(np.float32); ao = np.zeros((A2, A2), np.float32); ao[jj, ii] = occl(S0, O, nv.astype(np.float32), 72, rng)
        w = (zz > -1e8).astype(np.float32); ao = cv2.GaussianBlur(ao * w, (0, 0), .8) / np.maximum(cv2.GaussianBlur(w, (0, 0), .8), 1e-3)
        ao = cv2.resize(ao, (T2, T2), interpolation=cv2.INTER_LINEAR); tone = lambda a: .4 + .6 * np.clip(a, 0, 1) ** .8
        img = rgb * tone(ao)[..., None]; ih = have & (ao > .001); from scipy import ndimage as ni
        ix = ni.distance_transform_edt(~ih, return_distances=False, return_indices=True); img = img[ix[0], ix[1]]; png = (srgb(img)[::-1, :, ::-1] * 255 + .5).astype(np.uint8); cv2.imwrite(f"{WORK}/tex_{m}_{lv}.png", png)
        # vertex shade everywhere else
        def shade(P, N): cen = P.mean(1, keepdims=True); d = cen - P; d /= np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-6); O = P + N * 2.5 + d * 4.; return tone(soften(P.reshape(-1, 3), N.reshape(-1, 3), occl(S, O.reshape(-1, 3).astype(np.float32), N.reshape(-1, 3).astype(np.float32), 64, rng))).reshape(-1, 3)
        def merge(P, N, C, A, uv=False):
            first, F = weld(P, np.round(N * 12), np.round(srgb(np.broadcast_to(C, P.shape)) * 30)); f = F.ravel(); a = np.bincount(f, A.ravel()) / np.maximum(np.bincount(f), 1); V = P.reshape(-1, 3)[first]
            return dict(P=V, N=N.reshape(-1, 3)[first], C=np.c_[np.broadcast_to(C, P.shape).reshape(-1, 3)[first], a], I=F, UV=np.c_[(V[:, 0] - X0) / side, (Y0 + side - V[:, 1]) / side] if uv else None)
        t, rest = cls == 1, cls == 0; PS, CS = refine(P[rest], C[rest], c.get("edge", 110)); NS = true_normals(PS, crease(PS), Q); out = {"detail_1": merge(P[t], N[t], C[t], np.ones((t.sum(), 3)), True), "detail_2": merge(PS, NS, CS, shade(PS, NS))}
        wn = np.repeat(normals(walls)[0][:, None], 3, 1); cn = np.zeros_like(caps); cn[..., 2] = 1
        bare = face["plain"]; wc = np.array(c.get("side", (.70, .655, .58))); wn = np.concatenate([wn, np.repeat(normals(bare)[0][:, None], 3, 1)]); wp = np.concatenate([walls, bare])
        out["detail_3"] = backing(face, shade); cv2.imwrite(f"{WORK}/face_{m}_{lv}.png", (srgb(grade(face["img"].astype(np.float64), gain, sat))[..., ::-1] * 255 + .5).astype(np.uint8))
        out["walls"] = merge(wp, wn, wc, shade(wp, wn)); t = cls == 2
        if t.any(): up = np.zeros_like(P[t]); up[..., 2] = 1; out["water"] = merge(P[t], up, np.ones(3) * (0 if c.get("lit") else 1), np.ones((t.sum(), 3)), True)
        if len(SQ): SN = crease(SQ); out["sway"] = merge(SQ, SN, np.repeat(SC[:, None], 3, 1), shade(SQ, SN))      # hangs free, so the wind moves it
        if len(z["leafP"]): out["leaves"] = merge(z["leafP"], z["leafN"], np.repeat(grade(z["leafC"].astype(np.float64), gain, sat)[:, None], 3, 1), shade(z["leafP"], z["leafN"]))
        if len(z["fallP"]): q = z["fallP"]; n = np.repeat(normals(q)[0][:, None], 3, 1); K = z["fallK"]; out["falls"] = merge(q, n, np.concatenate([K, np.zeros(K.shape[:2] + (1,))], 2), np.ones(q.shape[:2]))
        if len(decks): dp = refine(decks, np.zeros((len(decks), 3)), 170)[0]; dn = np.zeros_like(dp); dn[..., 2] = 1; out["decks"] = merge(dp, dn, np.array(c.get("deckc", (.25, .225, .19))), shade(dp, dn))
        out["caps"] = merge(caps, cn, np.array(c.get("cap", (.83, .80, .735))), np.ones(caps.shape[:2])); parts.append((lv, out))
        for a in (P, caps, solid_): lo = np.minimum(lo, a.min((0, 1))); hi = np.maximum(hi, a.max((0, 1)))
        print("   shaded", f"{time.time()-t0:.0f}s", flush=True)
    settle(parts)
    # hand over to the packer
    d = f"{WORK}/pack_{m}"; os.makedirs(d, exist_ok=True); man = dict(map=m, bounds=dict(min=lo.round(1).tolist(), max=hi.round(1).tolist()), floor=float(min(z["base"] for z in Z.values())), levels=[])
    for lv, out in parts:
        L = dict(name=lv, tex=f"{WORK}/tex_{m}_{lv}.png", meshes=[])
        for nm, g in out.items():
            f = f"{d}/{lv}_{nm}"; np.c_[g["P"], g["N"], g["C"], g["UV"] if g["UV"] is not None else np.zeros((len(g["P"]), 2))].astype(np.float32).tofile(f + ".v"); I = g["I"]; I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]; I.astype(np.uint32).tofile(f + ".i"); L["meshes"].append(dict(name=nm, file=f, uv=g["UV"] is not None, **({"tex": f"{WORK}/face_{m}_{lv}.png"} if g.get("tex") else {}), nv=len(g["P"]), ni=I.size))
        man["levels"].append(L)
    json.dump(man, open(f"{d}/man.json", "w")); subprocess.run([NODE, f"{HERE}/pack.mjs", f"{d}/man.json", f"{SITE}/models/{m}.js"], check=True); print(m, "done", f"{time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    for m in sys.argv[1:]: main(m, list(cfg(m)["z"]))
