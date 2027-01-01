"""The game's own materials, evaluated on the processor: blended layers with their painted weights and height maps, colour
correction, tint masks, instance tints and painted vertex colours. The formulas follow the compiled shaders of the game.
The exporter keeps only the first colour texture of each material; the others are taken from the game's archive once (read
only) and kept as small copies in work/texcache."""
import os, shutil, subprocess
import cv2, numpy as np
from numba import njit, prange
from common import ROOT, WORK
TEX = 256
GAME = os.environ.get("CS2_GAME", "C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo")
CLI = f"{ROOT}/vrf/bin/Source2Viewer-CLI.exe"
LUM = np.array([.2125, .7154, .0721], np.float32)
DATA = {"g_tHeight1", "g_tHeight2", "g_tHeight3", "g_tTintMask", "g_tBlendModulation", "g_tMask"}     # plain numbers, not colours
WANT = {"csgo_environment.vfx": ("g_tHeight1",), "csgo_environment_blend.vfx": ("g_tHeight1", "g_tColor2", "g_tHeight2", "g_tColor3", "g_tHeight3"),
        "csgo_lightmappedgeneric.vfx": ("g_tLayer2Color", "g_tBlendModulation"), "csgo_simple_2way_blend.vfx": ("g_tColorB", "g_tMask", "g_tTintMask")}

def lin(c): c = np.asarray(c, np.float32); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype(np.float32)
def enc(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
def sat(x): return np.clip(x, 0, 1)
def smooth(a, b, x): t = sat((x - a) / np.maximum(b - a, 1e-6)); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * t

def colorize(c, t):
    """The game's tint: keeps the brightness of c and takes the hue of t."""
    T = np.maximum(t, .001); T = T / np.linalg.norm(T); L = (c @ LUM)[:, None]; return sat(T * np.minimum(L / float(T @ LUM), 3 * L * float(t.max())))

def water(p, bed, depth):
    """Colour of water over its bed: the bed fades with depth into the water's own colour, with the absorption set in the map's material."""
    fog, dec = lin(p.get("g_vWaterFogColor", [.5, .6, .6])[:3]), lin(p.get("g_vWaterDecayColor", [.4, .8, .9])[:3]); d = np.minimum(np.maximum(depth, 0) * 1.5 / 100, max(float(p.get("g_flWaterMaxDepth", 100)), .6))[..., None]
    T = np.exp((dec - 1) * float(p.get("g_flWaterDecayStrength", 6)) * d); f = 1 - np.exp(-d * float(p.get("g_flWaterFogStrength", .6))); return bed * np.sqrt(T) * (1 - f) + fog * T * f

def small(f):
    """A texture file as a small averaged RGBA copy."""
    a = cv2.imread(f, cv2.IMREAD_UNCHANGED)
    if a is None: raise OSError(f"cannot read {f}")
    if a.dtype == np.uint16: a = (a >> 8).astype(np.uint8)
    if a.ndim == 2: a = a[..., None].repeat(3, 2)
    if a.shape[2] == 3: a = np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
    return cv2.cvtColor(cv2.resize(a, (TEX, TEX), interpolation=cv2.INTER_AREA if min(a.shape[:2]) >= TEX else cv2.INTER_LINEAR), cv2.COLOR_BGRA2RGBA)

def params(vm):
    out = {}
    for k in ("IntParams", "FloatParams", "VectorParams", "TextureParams"): out.update(vm.get(k, {}))
    return out

def wanted(vm):
    """Names of the textures a material needs besides its first colour."""
    t = vm.get("TextureParams", {}); ip = vm.get("IntParams", {}); sh = vm.get("ShaderName", ""); w = WANT.get(sh, ())
    if not w and ip.get("F_TINT_MASK") == 1: w = ("g_tTintMask",)
    if sh == "csgo_environment_blend.vfx" and ip.get("F_ENABLE_LAYER_3") != 1: w = w[:3]
    if sh == "csgo_lightmappedgeneric.vfx" and ip.get("F_LAYERS") != 1: w = ()
    return [k for k in w if k in t]

def fetch(paths, glbdir):
    """Small copies of game textures by their path, from the exported folder or else from the game's archive."""
    C = f"{WORK}/texcache"; os.makedirs(C, exist_ok=True); stem = lambda p: os.path.splitext(os.path.basename(p))[0]; key = lambda p: f"{C}/{stem(p)}.npy"; ask = []
    for p in sorted(set(paths)):
        if os.path.exists(key(p)): continue
        f = f"{glbdir}/{stem(p)}.png"
        if os.path.exists(f): np.save(key(p), small(f))
        else: ask.append(p)
    for s in range(0, len(ask), 30):
        part = ask[s:s + 30]; tmp = f"{WORK}/textmp{os.getpid()}"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        subprocess.run([CLI, "-q", "-i", f"{GAME}/pak01_dir.vpk", "-f", ",".join(p + "_c" for p in part), "-d", "--threads", "2", "-o", tmp], check=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        for p in part:
            f = f"{tmp}/{os.path.splitext(p)[0]}"; f = next((f + e for e in (".png", ".exr", ".jpg") if os.path.exists(f + e)), None)
            if f: np.save(key(p), small(f))
            else: print("   no texture", p, flush=True)
        shutil.rmtree(tmp, ignore_errors=True); print("   textures", s + len(part), "of", len(ask), flush=True)
    return {p: np.load(key(p)) for p in set(paths) if os.path.exists(key(p))}

@njit(cache=True, parallel=True)
def sample(tex, base, n0, u, v, lod, lut, out):
    """Smooth lookups in one texture's chain of halved copies."""
    for q in prange(len(u)):
        l = min(7., max(0., lod[q])); l0 = int(l); fl = l - l0
        for k in range(4): out[q, k] = 0.
        for d in range(2):
            wl = fl if d else 1 - fl
            if wl < .02 or l0 + d > 7: continue
            n = n0 >> (l0 + d); b = base[l0 + d]; x = (u[q] - np.floor(u[q])) * n - .5; y = (v[q] - np.floor(v[q])) * n - .5; i = int(np.floor(x)); j = int(np.floor(y)); fx = x - i; fy = y - j
            for dj in range(2):
                for di in range(2):
                    w = wl * (fx if di else 1 - fx) * (fy if dj else 1 - fy); o = b + ((j + dj) % n) * n + (i + di) % n
                    for k in range(3): out[q, k] += w * lut[tex[o, k]]
                    out[q, 3] += w * tex[o, 3] / 255.

LIN = lin(np.arange(256) / 255).astype(np.float64); RAW = np.arange(256) / 255.

class Surfaces:
    def __init__(s, info, mats, glbdir):
        """info: load.py's list of materials. mats: the glb's own list."""
        V = [a.get("extras", {}).get("vmat", {}) for a in mats]; s.info = info; s.p = [params(v) for v in V]; s.sh = [v.get("ShaderName", "") for v in V]
        s.w = [wanted(v) if i["kind"] != "skip" else [] for v, i in zip(V, info)]; s.src = fetch([s.p[i][k] for i in range(len(mats)) for k in s.w[i]], glbdir); s.chain = {}
    def tex(s, k, colour=True):
        if (k, colour) not in s.chain:
            a = s.src[k]; L = []; b = np.zeros(8, np.int64); n = TEX; p = 0; lut = LIN if colour else RAW; f = np.dstack([lut[a[..., :3]], a[..., 3] / 255.])
            for l in range(8):
                b[l] = p; L.append((np.dstack([enc(f[..., :3]) if colour else f[..., :3], f[..., 3]]) * 255 + .5).astype(np.uint8).reshape(-1, 4)); p += n * n; f = f.reshape(n // 2, 2, n // 2, 2, 4).mean((1, 3)); n //= 2
            s.chain[k, colour] = (np.concatenate(L), b, lut, f.reshape(4)[:3].astype(np.float32))
        return s.chain[k, colour]
    def forget(s, keep=6):
        """Drop the prepared textures of the materials before, all but the last few."""
        for k in list(s.chain)[:-keep]: del s.chain[k]
    def get(s, k, uv, lod, colour=True):
        t, b, lut, _ = s.tex(k, colour); out = np.empty((len(uv), 4), np.float32); sample(t, b, TEX, np.ascontiguousarray(uv[:, 0], np.float32), np.ascontiguousarray(uv[:, 1], np.float32), lod.astype(np.float32), lut, out); return out

    def adjust(s, p, k, n, c, tint=True):
        """Colour correction about the texture's own average: contrast, saturation, brightness, then the texture tint, which sets the
        hue and leaves the brightness alone: artists pick very dark tints for rust and paint that is bright in the game."""
        con, sa, br = (float(p.get(f"g_fTextureColor{x}{n}", 1)) for x in ("Contrast", "Saturation", "Brightness")); t = lin(p.get(f"g_vTextureColorTint{n}", p.get("g_vTextureColorCorrectionTint", [1, 1, 1]) if n == "" else [1, 1, 1])[:3])
        t = t / max(float(t @ LUM), 1e-6) if t.max() > 0 else t
        if con == 1 and sa == 1 and br == 1 and (not tint or np.ptp(t) < 1e-4): return c
        if con != 1: a = s.tex(k)[3]; c = a + (c - a) * con
        l = (c @ LUM)[:, None]; c = (l + (c - l) * sa) * br; return np.maximum(c * t if tint else c, 0)

    def layer(s, mi, n, uvs, lod, inst):
        """One layer of an environment material: its colour, and its height texture with the finished tint mask in the second channel."""
        p = s.p[mi]; k = s.info[mi]["img"] if n == 1 else p.get(f"g_tColor{n}"); hk = p.get(f"g_tHeight{n}"); st = int(p.get(f"g_nUVSet{n}", 1)); uv = uvs[2 if st == 0 else 1 if st == 2 else 0]
        sc = p.get(f"g_vTexCoordScale{n}", [1, 1]); of = p.get(f"g_vTexCoordOffset{n}", [0, 0]); r = np.radians(float(p.get(f"g_flTexCoordRotation{n}", 0))); ce = np.array(p.get(f"g_vTexCoordCenter{n}", [.5, .5])[:2], np.float32)
        if r or sc[0] != 1 or sc[1] != 1 or of[0] or of[1]:
            q = uv - ce; q = np.c_[q[:, 0] * np.cos(r) - q[:, 1] * np.sin(r), q[:, 0] * np.sin(r) + q[:, 1] * np.cos(r)]; uv = q * np.array(sc[:2], np.float32) + ce + np.array(of[:2], np.float32); lod = lod + np.log2(max(abs(sc[0] * sc[1]), 1e-6)) / 2
        h = s.get(hk, uv, lod, False) if hk in s.src else np.full((len(uv), 4), .5, np.float32); h[:, 1] = tm = sat((float(p.get(f"g_fTintMaskContrast{n}", 1)) * (h[:, 1] - .5) + .5) * float(p.get(f"g_fTintMaskBrightness{n}", 1)))
        if k not in s.src: return np.full((len(uv), 3), .3, np.float32), h
        raw = s.get(k, uv, lod)[:, :3]; c = mix(s.adjust(p, k, n, raw, False) if int(p.get(f"g_nColorCorrectionMode{n}", 0)) == 1 else raw, s.adjust(p, k, n, raw), tm[:, None])
        am = float(p.get("g_flModelTintAmount", 1)) * (1 - min(1., float(inst.min())))
        if int(p.get(f"g_bModelTint{n}", 1)) and am > 0: c = mix(c, colorize(c, inst), (tm * am)[:, None])
        return sat(c), h

    def shade(s, mi, uv, uv2, flat, B, V, N, lod):
        """Linear colour and alpha of material mi at points: two uv sets, a flat projection of the world, blend paint B, vertex paint V, normals N, mip level."""
        p = s.p[mi]; sh = s.sh[mi]; I = s.info[mi]; img = I["img"]; ct = lin(p.get("g_vColorTint", [1, 1, 1])[:3]); fc = np.array(I["f"], np.float32); inst = fc / np.maximum(ct, 1e-3); one = np.ones(len(uv), np.float32); vec = lambda k: lin(p.get(k, [1, 1, 1])[:3])
        if "black" in sh: return np.c_[np.full((len(uv), 3), .005, np.float32), one]
        if I["kind"] == "water": return np.c_[water(p, np.full((len(uv), 3), .3), np.full(len(uv), 50.)), one].astype(np.float32)
        if img not in s.src: return np.c_[np.broadcast_to(.5 * fc, (len(uv), 3)), one]
        if sh in ("csgo_environment.vfx", "csgo_environment_blend.vfx"):
            uvs = (uv, uv2, flat); wt = lambda n, h: one * 0 if int(p.get(f"g_nVertexColorMode{n}", 0)) == 2 else one if int(p.get(f"g_nVertexColorMode{n}", 0)) == 1 else h[:, 1]; c, h = s.layer(mi, 1, uvs, lod, inst); vw = wt(1, h)
            if sh.endswith("blend.vfx"): c, vw = s.blend(p, mi, c, h, uvs, lod, B, N, inst, vw, wt)
            return np.c_[c * mix(1., ct * mix(1., V[:, :3], V[:, 3:]), sat(vw)[:, None]), one].astype(np.float32)
        a = s.get(img, uv, lod); al = a[:, 3]; c = a[:, :3]
        if sh == "csgo_lightmappedgeneric.vfx" and s.w[mi] and p["g_tLayer2Color"] in s.src:
            M = s.get(p["g_tBlendModulation"], uv, lod, False) if p.get("g_tBlendModulation") in s.src else np.full((len(uv), 4), .5, np.float32); b = B[:, 0]; md = int(p.get("F_FANCY_BLENDING", 0)); g = M[:, 3] if md == 3 else M[:, 1]; so = M[:, 0] if md == 1 else float(p.get("g_flBlendSoftness", .01)); edge = lambda x, so: smooth(np.maximum(0, g - so), np.minimum(1, g + so), x)
            t = edge(b, so) if md else b; c = c * vec("g_vLayer1Tint")
            if md > 1: e = edge(sat(b - float(p.get("g_flLayerBorderOffset", 0))), float(p.get("g_flLayerBorderSoftness", .5))); c = c * mix(1., vec("g_vLayerBorderTint"), ((1 - np.abs(2 * e - 1)) * float(p.get("g_flLayerBorderStrength", .5)))[:, None])
            return np.c_[mix(c, s.get(p["g_tLayer2Color"], uv, lod)[:, :3] * vec("g_vLayer2Tint"), t[:, None]) * fc, al].astype(np.float32)
        f = ct * mix(1., inst, float(p.get("g_flModelTintAmount", 1))); mk = s.get(p["g_tTintMask"], uv, lod, False) if "g_tTintMask" in s.w[mi] and int(p.get("F_TINT_MASK", 0)) and p["g_tTintMask"] in s.src else None
        if sh == "csgo_simple_2way_blend.vfx" and p.get("g_tColorB") in s.src and p.get("g_tMask") in s.src:
            M = s.get(p["g_tMask"], uv, lod, False)[:, 0]; w = np.maximum(B[:, 3], .1); t = smooth(np.maximum(0, M - w), np.minimum(1, M + w), B[:, 0])[:, None]; d = s.get(p["g_tColorB"], uv, lod)[:, :3]; mk = np.ones((len(uv), 4), np.float32) if mk is None else mk
            return np.c_[mix(c * mix(1., f, mk[:, :1]), d * mix(1., f, mk[:, 1:2]), t), al].astype(np.float32)
        paint = int(p.get("F_PAINT_VERTEX_COLORS", 0)) == 1
        if "overlay" in sh: c = s.adjust(p, img, "", c); al = al * (V[:, 3] if paint else 1) * float(p.get("g_flOpacityScale", 1))
        c = c * (f if mk is None else mix(1., f, sat(mk[:, :1] + float(p.get("g_flInverseBlendTint", 0)))))
        if paint: c = c * np.where(V[:, :3].sum(1, keepdims=True) > 0, V[:, :3], 1.)
        return np.c_[c, al].astype(np.float32)

    def blend(s, p, mi, c, h1, uvs, lod, B, N, inst, vw, wt):
        """Lay the second and third layer over the first, by painted weight, by the way the surface faces and by height."""
        f = lambda k, d: float(p.get(k, d)); new = int(p.get("F_USE_NEW_BLENDING", 0)) == 1; z1, S1 = f("g_flHeightMapZeroPoint1", .5), f("g_flHeightMapScale1", 1); under = (h1[:, 0] - z1) * S1; up = 0.
        H1 = S1 + np.clip(B[:, 3] + f("g_flBlendSoftness2", .01), 1e-4, 1); vs = [(h1[:, 0] - z1) * H1]; lo, hi = -z1 * H1, (1 - z1) * H1
        for n in (2, 3):
            if n == 3 and int(p.get("F_ENABLE_LAYER_3", 0)) != 1 or not p.get(f"g_tColor{n}"): break
            a = sat(B[:, n - 2] * 1.1 - .05)
            if int(p.get(f"F_BLEND_BY_FACING_DIRECTION_{n}", 0)):
                q = p.get(f"g_vFacingDirectionMaskSoftness{n}", p.get(f"g_vFacingDirectionMaskFalloff{n}", .1)); q = float(q[0] if isinstance(q, (list, tuple)) else q)
                a = a * sat((N @ np.array(p.get(f"g_vFacingDirection{n}", [0, 0, 1])[:3], np.float32) - 1 + 2 * f(f"g_flFacingDirectionMaskSpread{n}", .5)) / max(2 * q, 1e-4) + .5)
            if not new and min(S1, f(f"g_flHeightMapScale{n}", 1)) >= 0 and not (a > .001).any(): continue      # with a negative height scale the layer shows where nothing is painted
            cn, h = s.layer(mi, n, uvs, lod, inst); z, S = f(f"g_flHeightMapZeroPoint{n}", .5), f(f"g_flHeightMapScale{n}", 1); sf = np.clip(B[:, 3] + f(f"g_flBlendSoftness{n}", .01), 1e-4, 1); mk = mix(.5, h[:, 0], f(f"g_flMaskWithHeight{n}", 0))
            bs, bp, bo = f(f"g_flBorderSoftness{n}", .1), f(f"g_flBorderSpread{n}", .1), f(f"g_flBorderOffset{n}", 0); am = p.get(f"g_vBorderLayerAmount{n}", [1, 0]); b0, b1 = (sat(float(am[i]) * mk * 2) for i in (0, 1)); fx = int(p.get(f"F_BLEND_EFFECTS_{n}", 0))
            if new:
                u = 2 * a - 1; kn = (h[:, 0] - z) * S; d = kn + u + np.maximum(up, 0) - f(f"g_flUnderlyingHeightMapInfluence{n}", 1) * under; q = sf * .25; e = .02 + q
                t = mix(sat(.5 + d / (2 * sf)), 1, sat((sat(a + d * .1 + .2) - (.98 - q)) / e)); t = mix(t, 0, sat((e - sat(a + d * .05 - .05)) / e)); w = sat(t * mk * 2)
                if fx and bp > 0: g = sat(a * 5) * sat((1 - a) * 5); r = bp * (.5 + .5 * max(abs(S1), abs(S))) * g; q = sf + bs; e = (1 - smooth(r - q, r + q, np.abs(d + bo))) * (1 - sat(q / bp * .01)) * sat(g * mix(4, 1, sat(q * .5))) * mix(b0, b1, w); b0 = b1 = e
                under = mix(under, kn, w); up = u
            else:
                H = S + sf; Ha = H - 2 * sf; Ha = np.where(np.abs(Ha) < 1e-4, 1e-4, Ha); sh = mix(lo - (1 - z) * H - sf, hi + z * H, a); vs.append((h[:, 0] - z) * Ha + sh); top = np.maximum.reduce(vs); d = [np.maximum(v - top + sf, 0) for v in vs]; w = sat(d[-1] / np.maximum(sum(d), 1e-6) * mk * 2)
                if fx and n == 2:
                    g = sat(a * 10) * sat((1 - a) * 10); x = (h1[:, 0] - z1) * (H1 + bs); y = (h[:, 0] - z) * (Ha - bs) + sh - bs; l = y + (bp + bo) * g; j = x + (bp - bo) * g; q = sf + bs; m1, m2 = np.maximum(x, l) - q, np.maximum(j, y) - q; r = lambda v, m: np.maximum(0, v - m)
                    e = r(l, m1) / (r(x, m1) + .001 + r(l, m1)) * r(j, m2) / (r(j, m2) + .001 + r(y, m2)); b0, b1 = b0 * e, b1 * e
                else: b0 = b1 = w * 0
            if fx:
                md = int(p.get(f"F_BORDER_BLEND_MODE_{n}", 0)); BT = lin(p.get(f"g_vBorderTint{n}", [1, 1, 1])[:3]); b0, b1 = b0[:, None], b1[:, None]
                if md == 3: c, cn = mix(c, colorize(c, BT), b0), mix(cn, colorize(cn, BT), b1)
                elif md == 1: c, cn = mix(c, BT, b0), mix(cn, BT, b1)
                else: k = 2 if md == 2 else 1; c, cn = c * mix(1, BT * k, b0), cn * mix(1, BT * k, b1)
            w = w[:, None]; ov = f(f"g_flColorOverlay{n}", 0)
            if ov: c = c * mix(1., enc(cn) * 2, w * ov)
            c = mix(c, cn, w * f(f"g_flColorReplace{n}", 1)); vw = mix(vw, wt(n, h), w[:, 0])
        return sat(c), vw
