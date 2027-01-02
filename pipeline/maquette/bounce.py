"""Light that does not come straight from the sun: sky through windows and doors, sunlight off walls and floors, and the
map's own lamps, followed through the whole real map. Adds `bounce` to models/<map>-light.js. Run after light.py.
Needs the map package for its lamps. The work is split in parts that can run side by side, each with its own rays:
    PY bounce.py mirage --part 0     and the same for 1 and 2 (about 1 GB each), then
    PY bounce.py mirage              averages the parts and stores the pictures"""
import argparse, json, os, pickle, re, subprocess, sys, time
import cv2, numpy as np
from PIL import Image
from scipy import ndimage as ni
from common import *
from config import cfg
from plan import CELL, Grid
from cut import FINE, normals, scene
from light import fine
from passes import glow, through

VPK = "C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/maps"
VRF = f"{ROOT}/vrf/bin/Source2Viewer-CLI.exe"
UP, SIDE, HEIGHTS = 512, 256, (34, 104)      # pixels of the pictures for floors and for walls, and the heights the walls are sampled at
SUNS = {"ct": (114, 38.5), "t": (-112, 35.5)}  # as THEMES in looks.js; 0 is south, 90 east
TERMS = ["sky", "ct", "t", "lamps"]
RANGE = dict(sky=1.2, ct=.6, t=.6, lamps=3.)   # what white stands for; stored as a square root
WALLS = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]], np.float32)
LUMEN = 20.                                     # makes a 600 lumen lamp light the floor four steps below it to about 0.3

def lamps(m):
    t = subprocess.run([VRF, "-i", f"{VPK}/de_{m}.vpk", "--vpk_filepath", f"maps/de_{m}/entities/default_ents.vents_c", "-b", "DATA"], capture_output=True, text=True, encoding="utf8", errors="replace").stdout
    out = []
    for b in re.split("m_connections", t):
        c = re.search(r'classname = "light_(rect|omni2|barn|spot)', b)
        if not c: continue
        g = lambda k, d=None: (re.findall(rf"(?m)^\s*{k} = (.+)$", b) or [d])[-1]; v = lambda k: [float(x) for x in re.findall(r"-?[\d.]+(?:e-?\d+)?", g(k))]
        if g("enabled", "true").strip() != "true": continue
        p, y, _ = np.radians(v("angles")); f = np.array([np.cos(p) * np.cos(y), np.cos(p) * np.sin(y), -np.sin(p)]); r = np.array([-np.sin(y), np.cos(y), 0]); u = np.cross(f, r)
        col = np.array(v("color")) / 255; col = np.where(col <= .04045, col / 12.92, ((col + .055) / 1.055) ** 2.4); col /= col @ [.2126, .7152, .0722]; col = .75 * col + .25   # eyes take some of the colour out of a lamp
        size = v("size_params"); omni = c[1] == "omni2"; a = [np.cos(np.radians(min(float(g(k, 180)), 359) / 2)) for k in ("inner_angle", "outer_angle")] if omni else (0, 0)
        out.append(dict(o=v("origin"), f=f, r=r * size[0] / 2, u=u * size[1] / 2, c=col * float(g("brightness_lumens", 0)) * float(g("brightnessscale", 1)) * LUMEN / (2 if omni else 1), range=float(g("range", 900)), omni=omni, a=a, direct=g("directlight", '"1"').strip('" ') != "0"))
    return {k: np.array([l[k] for l in out]) for k in out[0]} if out else None

class Light:
    def __init__(s, P, C, T, G, L, rng):
        v = T > 0; s.S = scene(P); s.hard = scene(P[~v]); s.soft = scene(P[v]) if v.any() else None; s.T = T; s.Ts = T[v]; s.G = G; s.n = normals(P)[0].astype(np.float32); s.C = np.clip(C.astype(np.float32), .02, .8); s.L = L; s.rng = rng
        s.suns = np.array([[np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)] for a, e in (np.radians(x) for x in SUNS.values())], np.float32)
    def touch(s, o, d): r = s.S.run(o, d, output=1); return r["primID"], r["tfar"]   # the nearest thing, see-through or not
    def first(s, o, d):
        """The first thing a ray does not pass through: its triangle (-1 is the sky) and the distance."""
        r = s.S.run(o, d, output=1); h, t = r["primID"].copy(), r["tfar"].copy(); k = np.nonzero(h >= 0)[0]; k = k[s.T[h[k]] > 0]
        for _ in range(7):
            k = k[s.rng.random(len(k)) < s.T[h[k]]]
            if not len(k): break
            q = (o[k] + d[k] * (t[k] + .4)[:, None]).astype(np.float32); r = s.S.run(q, d[k], output=1); h[k] = r["primID"]; t[k] = np.where(r["primID"] >= 0, t[k] + .4 + r["tfar"], 1e9); k = k[h[k] >= 0]; k = k[s.T[h[k]] > 0]
        return h, t
    def within(s, o):   # no chance in here: every part must choose the same points
        """Inside a crate or a wall one looks at the backs of things: true where most directions do."""
        b = np.zeros(len(o), int)
        for d in np.float32([[1, .1, .1], [-1, .1, .12], [.1, 1, .1], [.1, -1, .12], [.1, .1, 1]]): r = s.S.run(o, np.ascontiguousarray(np.broadcast_to(d / np.linalg.norm(d), o.shape)), output=1); h = r["primID"]; b += (h >= 0) & (s.n[h] @ d > 0) & (r["tfar"] < 160)
        return b >= 3
    def free(s, o, d, far=None):
        """Share of the light that gets from o along d."""
        v = (s.hard.run(o, d, query="OCCLUDED", dists=far) < 0).astype(np.float32)
        if s.soft is None or not len(o): return v
        far = np.full(len(o), 1e9) if far is None else far.astype(np.float64); k = np.nonzero(v > 0)[0]; q, gone = o[k], np.zeros(len(k))
        for _ in range(6):
            if not len(k): break
            r = s.soft.run(q, d[k], output=1); h = r["primID"]; on = (h >= 0) & (gone + r["tfar"] < far[k]); k, q, h, t = k[on], q[on], h[on], r["tfar"][on]; v[k] *= s.Ts[h]; q = (q + d[k] * (t + .4)[:, None]).astype(np.float32); gone = gone[on] + t + .4
        return v
    def toward(s, o, n, k, first):
        """Light from lamp k[i] straight onto point i."""
        L = s.L; q = s.rng.uniform(-1, 1, (2, len(o), 1)); v = L["o"][k] + L["r"][k] * q[0] + L["u"][k] * q[1] + L["f"][k] * 2 - o; d2 = (v * v).sum(1); d = np.sqrt(d2); v = (v / d[:, None]).astype(np.float32)
        nl = np.maximum((v * n).sum(1), 0); e = -(v * L["f"][k]).sum(1); a = L["a"][k]; t = np.clip((e - a[:, 1]) / np.maximum(a[:, 0] - a[:, 1], 1e-3), 0, 1); lobe = np.where(L["omni"][k], t * t * (3 - 2 * t), np.maximum(e, 0))
        w = nl * lobe * np.maximum(1 - (d / L["range"][k]) ** 4, 0) ** 2 / (d2 + 400); w = np.where(L["direct"][k] | (not first), w, 0); i = np.nonzero((w > 1e-9) & (d > 16))[0]; vis = np.zeros(len(o), np.float32)
        if len(i): vis[i] = s.free(o[i], v[i], (d[i] - 14).astype(np.float32))
        return L["c"][k] * (w * vis)[:, None]
    def near(s, o, p):  # one lamp for each point, mostly those that matter
        w = np.stack([s.L["c"][j].mean() * (s.L["range"][j] > 0) / (((o - s.L["o"][j].astype(np.float32)) ** 2).sum(1) + 2500) for j in range(len(s.L["o"]))], 1); c = np.cumsum(w, 1); k = np.minimum((c < (p * c[:, -1])[:, None]).sum(1), w.shape[1] - 1); return k, c[:, -1] / w[np.arange(len(o)), k]
    def gather(s, o, n, rays, log):
        """Everything that reaches the points o facing n, except the sun itself: (terms, points, rgb)."""
        N = len(o); R = np.zeros((4, N, 3), np.float32); t0 = time.time()
        straight = np.zeros((N, 3), np.float32)
        if s.L:
            for j in range(len(s.L["o"])):
                i = np.nonzero(((o - s.L["o"][j]) ** 2).sum(1) < s.L["range"][j] ** 2)[0]; k = np.full(len(i), j)
                for _ in range(6): straight[i] += s.toward(o[i], n[i], k, True) / 6
        shift = s.rng.random((N, 2)); a = np.where(np.abs(n[:, 2:]) > .9, [[1, 0, 0]], [[0, 0, 1]]); tx = np.cross(a, n); tx /= np.linalg.norm(tx, axis=1)[:, None]; ty = np.cross(n, tx)
        for q in range(rays):
            u = (shift + [q * .7548776662, q * .5698402910]) % 1; r = np.sqrt(u[:, 0]); ph = u[:, 1] * 2 * np.pi
            d = (tx * (r * np.cos(ph))[:, None] + ty * (r * np.sin(ph))[:, None] + n * np.sqrt(1 - u[:, :1])).astype(np.float32); p = o; I = np.arange(N); T = np.ones((N, 3), np.float32)
            for b in range(3):
                h, t = s.first(p, d); out = h < 0; k = out & (d[:, 2] > 0); R[0, I[k]] += T[k]; i = np.nonzero(~out)[0]
                if not len(i): break
                h, d0 = h[i], d[i]; e = s.G[h]; R[0, I[i]] += T[i] * e[:, :1]; R[3, I[i]] += T[i] * e[:, 1:]; m = s.n[h]; m = np.where(((m * d0).sum(1) > 0)[:, None], -m, m); p = (p[i] + d0 * t[i][:, None] + m * .6).astype(np.float32); T = T[i] * s.C[h]; I = I[i]
                for z in (0, 1):
                    nl = m @ s.suns[z]; k = np.nonzero(nl > .01)[0]; v = s.free(p[k], np.ascontiguousarray(np.broadcast_to(s.suns[z], (len(k), 3)))); R[1 + z, I[k]] += T[k] * (nl[k] * v)[:, None]
                if s.L and b < 2: k, w = s.near(p, s.rng.random(len(p)).astype(np.float32)); R[3, I] += np.minimum(T * s.toward(p, m, k, False) * w[:, None], 6)
                g = s.rng.normal(size=(len(p), 3)); g /= np.linalg.norm(g, axis=1)[:, None]; d = m + g * .999; d = (d / np.linalg.norm(d, axis=1)[:, None]).astype(np.float32)
            if q in (0, rays // 2): print("   ", log, N, "points, ray", q + 1, "of", rays, f"{time.time()-t0:.0f}s", flush=True)
        R /= rays; R[3] += straight; return R

def smooth(v, ok, z, px):
    """Takes the grain out without blurring across steps in height, then fills the places nobody can stand."""
    a = np.where(ok[..., None], v, 0).astype(np.float32)
    for step in (1, 2, 4):
        s, w = np.zeros_like(a), np.zeros(ok.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                r = (slice(None), slice(None)); sh = lambda q: np.roll(q, (dy * step, dx * step), (0, 1)); k = sh(ok) * np.exp(-((sh(z) - z) / 14) ** 2) * (2 - abs(dx)) * (2 - abs(dy)); k = np.where(ok, k, 0).astype(np.float32); s += sh(a) * k[..., None]; w += k
        b = s / np.maximum(w, 1e-6)[..., None]; a = b if step < 4 else a + (b - a) * np.exp(-a.mean(2, keepdims=True) / .05)   # faint light is the grainiest
    i = ni.distance_transform_edt(~ok, return_distances=False, return_indices=True); return a[i[0], i[1]]

def daylight(v):
    """A little sky through a window shows in a dim room, so the faintest of it counts for more."""
    return v * (1 + 4 * np.exp(-v.mean(-1, keepdims=True) / .1))

def bright(v): return sum(v[i] @ np.float32([.2126, .7152, .0722]) * w for i, w in enumerate((.85, .9, .9, .8)))

def adapt(v, ok, px):
    """Eyes get used to a dim hall. Lifts each area towards the brightness of the others by part of what it lacks, wide enough to keep the shape of the light within a room."""
    l = bright(v); w = ok.astype(np.float32); s = 120 / px
    return np.clip((.34 / (cv2.GaussianBlur(l * w, (0, 0), s) / np.maximum(cv2.GaussianBlur(w, (0, 0), s), 1e-4) + .03)) ** .62, .85, 3.6)

def stray(v, l, most=.09):
    """The game never lets a covered passage go black. Gives the darkest spots a little daylight, which is gone as soon as there is light of their own."""
    return v + most * np.exp(-l / .06)[..., None]

def main(m, rays, part=0):
    t0 = time.time(); c = cfg(m); lvs = list(c["z"]); info = json.load(open(f"{WORK}/mats_{m}.json")); z = mapped(f"{WORK}/soup_{m}.npz"); P, M, C = z["P"], z["M"], z["C"]
    g = glow(info)[:, [0, 1, 1, 1]]
    if c.get("lit"): g[[i["kind"] == "water" for i in info], 1:] = c["lit"]      # lamps under the water
    T, G = through(info, c.get("drop", "$^"))[M], g[M]
    L = {lv: pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb")) for lv in lvs}; E = {lv: pickle.load(open(f"{WORK}/final_{m}_{lv}.pkl", "rb")) for lv in lvs}; H, ras = fine(Grid(L[lvs[0]]["ov"])); side = H.n * FINE
    k = (T >= 0) & (normals(P)[1] > 1.5); P, C, T, G = P[k], C[k], T[k], G[k]; del M, z; J = lamps(m); S = Light(P, C, T, G, J, np.random.default_rng(7 + part)); print(m, "triangles", len(P), "see-through", int((T > 0).sum()), "glowing", int((G.max(1) > 0).sum()), "lamps", len(J["o"]) if J else 0, f"{time.time()-t0:.0f}s", flush=True)
    up2 = lambda r: np.repeat(np.repeat(r, CELL // FINE, 0), CELL // FINE, 1); at = lambda r, x, y: r[np.clip(((y - H.y0) / FINE).astype(int), 0, H.n - 1), np.clip(((x - H.x0) / FINE).astype(int), 0, H.n - 1)]
    def spots(lv, n):
        """What one sees from above at every pixel of the open floor: its height, or nothing inside a thing too tall to look over."""
        px = side / n; x, y = np.meshgrid(H.x0 + (np.arange(n) + .5) * px, H.y0 + (np.arange(n) + .5) * px); ok = at(ni.binary_dilation(ras(E[lv]["open"]), iterations=2), x, y); f = at(up2(L[lv]["F"]).astype(np.float32), x, y)
        o = np.c_[x[ok], y[ok], f[ok] + 70].astype(np.float32); h, t = S.touch(o, np.ascontiguousarray(np.broadcast_to(np.float32([0, 0, -1]), o.shape))); good = (h >= 0) & (S.n[h][:, 2] > .2) & (t < 110) & ~S.within(o); top = np.where(good, o[:, 2] - t, f[ok]); f[ok] = top; v = ok.copy(); v[ok] = good; return x, y, f, v
    for lv in lvs:
        x, y, f, ok = spots(lv, UP); o = np.c_[x[ok], y[ok], f[ok] + 2].astype(np.float32); R = S.gather(o, np.broadcast_to(np.float32([0, 0, 1]), o.shape), rays, f"{lv} floors"); raw = dict(f=f, ok=ok, R=R)
        for i, t in enumerate(TERMS): print("     ", t, "floors", np.percentile(R[i].mean(1), [5, 25, 50, 75, 95, 99]).round(3).tolist(), flush=True)
        x, y, f, ok = spots(lv, SIDE); O, N, bad = [], [], np.zeros(ok.sum(), bool)
        for h in HEIGHTS:
            o = np.c_[x[ok], y[ok], f[ok] + h].astype(np.float32); d, t = S.touch(np.c_[o[:, :2], f[ok] + 3].astype(np.float32), np.ascontiguousarray(np.broadcast_to(np.float32([0, 0, 1]), o.shape))); o[:, 2] = np.minimum(o[:, 2], np.where(d < 0, 1e9, f[ok] + 3 + t - 6))   # under a low ceiling
            bad |= S.within(o)
            for b in range(4): O.append(o); N.append(np.broadcast_to(WALLS[b], o.shape))
        R = S.gather(np.concatenate(O), np.concatenate(N), max(rays * 2 // 3, 1), f"{lv} walls").reshape(4, 8, -1, 3)[:, :, ~bad]; ok[ok] = ~bad; raw |= dict(f2=f, ok2=ok, R2=R); np.savez(f"{WORK}/bounce_{m}_{lv}_{part}.npz", side=side, **raw); print("  ", lv, "done", f"{time.time()-t0:.0f}s", flush=True)

def mistaken(m, lv, f, ok, side):
    """Spots whose light was worked out for the ground below a walkway, because the floor heights have a small gap there: the model shows a floor well above, level with the floor around."""
    n = len(f); px = side / n; z = np.load(f"{WORK}/cut_{m}_{lv}.npz"); top, (X0, Y0, w) = z["Z4"], z["frame"]; H = Grid(pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb"))["ov"]); x, y = np.meshgrid(H.x0 + (np.arange(n) + .5) * px, H.y0 + (np.arange(n) + .5) * px)
    t = top[((y - Y0) / w * len(top)).astype(int).clip(0, len(top) - 1), ((x - X0) / w * len(top)).astype(int).clip(0, len(top) - 1)]; near = ni.maximum_filter(np.where(ok, f, -1e9), 2 * int(np.ceil(50 / px)) + 1)
    return ok & (t > f + 50) & (np.abs(t - near) < 24)

def pack(m, parts=1):
    """Averages the parts, smooths them and stores the pictures."""
    enc = lambda v, r: (np.sqrt(np.clip(v / r, 0, 1)) * 255).round().astype(np.uint8); out = {}
    for lv in cfg(m)["z"]:
        Z = [np.load(f"{WORK}/bounce_{m}_{lv}_{i}.npz") for i in range(parts)]; z = {k: Z[0][k] for k in ("side", "f", "ok", "f2", "ok2")}; z |= {k: np.mean([q[k] for q in Z], 0) for k in ("R", "R2")}; side = float(z["side"]); n = f"{WORK}/bounce_{m}_{lv}"
        for a, b, c in (("f", "ok", "R"), ("f2", "ok2", "R2")): q = mistaken(m, lv, z[a], z[b], side); z[c] = z[c][..., ~q[z[b]], :]; z[b] = z[b] & ~q; print("   left to their neighbours", int(q.sum()), "of", int(z[b].sum()))
        f, ok, R = z["f"], z["ok"], z["R"]; v = np.zeros((4, UP, UP, 3), np.float32); v[:, ok] = R; v[0] = smooth(v[0], ok, f, side / UP); v[0] = daylight(v[0]); g = adapt(v, ok, side / UP); big = np.zeros((UP * 2, UP * 2, 3), np.uint8)
        v = np.stack([smooth(q * g[..., None], ok, f, side / UP) for q in v]); v[0] = stray(v[0], bright(v))
        for i, t in enumerate(TERMS): big[(i // 2) * UP:, (i % 2) * UP:][:UP, :UP] = enc(v[i], RANGE[t])[::-1]
        print("  ", m, lv, "lifted by", np.percentile(g[ok], [5, 50, 95]).round(2).tolist()); g = cv2.resize(g, (SIDE, SIDE), interpolation=cv2.INTER_AREA); f, ok, R = z["f2"], z["ok2"], z["R2"]; wall = np.zeros((SIDE * 5, SIDE * 8, 3), np.uint8)
        for j in range(8):
            v = np.zeros((4, SIDE, SIDE, 3), np.float32); v[:, ok] = R[:, j]; v[0] = daylight(smooth(v[0], ok, f, side / SIDE)); v = np.stack([smooth(q * g[..., None], ok, f, side / SIDE) for q in v]); v[0] = stray(v[0], bright(v), .06)
            for i, t in enumerate(TERMS): wall[i * SIDE:, j * SIDE:][:SIDE, :SIDE] = enc(v[i], RANGE[t])[::-1]
        i = ni.distance_transform_edt(~ok, return_distances=False, return_indices=True); z0 = cv2.GaussianBlur(f[i[0], i[1]], (0, 0), .7); lo, hi = float(z0.min()), float(z0.max()) + 1; wall[4 * SIDE:, :SIDE] = ((z0 - lo) / (hi - lo) * 255).round().astype(np.uint8)[::-1, :, None]
        Image.fromarray(big).save(n + "_up.png"); Image.fromarray(wall).save(n + "_side.png"); out[lv] = dict(up=n + "_up.png", side=n + "_side.png", floor=[lo, hi])
    json.dump(dict(map=m, levels=out, range=[RANGE[t] for t in TERMS]), open(f"{WORK}/bounce_{m}.json", "w")); subprocess.run(["node", f"{HERE}/bounce.mjs", f"{WORK}/bounce_{m}.json", f"{SITE}/models/{m}-light.js"], check=True)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("maps", nargs="+"); a.add_argument("--rays", type=int, default=170); a.add_argument("--part", type=int); a.add_argument("--parts", type=int, default=3); a = a.parse_args()
    for m in a.maps: main(m, a.rays, a.part) if a.part is not None else pack(m, a.parts)
