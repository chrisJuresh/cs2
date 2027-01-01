"""Numbers for finished models: python check.py [map ...]
Decodes models/<map>.js and compares it with the radar masks, the throw origins and the position points."""
import subprocess, sys, json, pickle
import cv2, numpy as np
from scipy import ndimage as ni
from embreex import rtcore_scene as rtc
from embreex.mesh_construction import TriangleMesh
from shapely import contains_xy, points, distance
from common import *
from config import cfg

def scene(t):
    s = rtc.EmbreeScene(); v = np.ascontiguousarray(t.reshape(-1, 3).astype(np.float32)); TriangleMesh(s, v, np.arange(len(v), dtype=np.int32).reshape(-1, 3)); return s

def down(S, p, up=40., size=0):
    """Height of the first surface under points (nan if none)."""
    o = p.astype(np.float32).copy(); o[:, 2] += up; d = np.tile(np.array([0, 0, -1], np.float32), (len(o), 1)); r = S.run(o, d, output=True); z = np.where(r["primID"] >= 0, o[:, 2] - r["tfar"], np.nan); return z

def main(m):
    out = f"{WORK}/chk_{m}"; subprocess.run(["node", f"{HERE}/unpack.mjs", f"{SITE}/models/{m}.js", out], check=True, stdin=subprocess.DEVNULL)
    J = json.load(open(out + ".json")); T = np.fromfile(out + ".bin", np.float32).reshape(-1, 3, 3); D = site_data()["maps"]["de_" + m]; ov = D["ov"]; a = 0; parts = []
    for e in J["meta"]: parts.append((e["level"], e["name"], T[a:a + e["tris"]])); a += e["tris"]
    res = {"MB": round(J["bytes"] / 1e6, 2), "tris": len(T), "finite": bool(np.isfinite(T).all())}
    S = scene(T); fl = [t for _, n, t in parts if n.startswith("detail") or n in ("walls", "water")]; cap = scene(np.concatenate([t for _, n, t in parts if n in ("caps", "decks")]))
    P = []                       # throw origins and position points
    def walk(o):
        if isinstance(o, dict):
            if "stand" in o and o["stand"]: P.append((*o["stand"][:3], 0))
            if {"x", "y", "z", "kills"} <= o.keys(): P.append((o["x"], o["y"], o["z"], 1))
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk({k: v for k, v in D.items() if k != "ov"}); P = np.unique(np.round(np.array(P, float), 1), axis=0)
    lvl = np.where((ov["low"] is not None) & (P[:, 2] < (ov["low"] if ov["low"] is not None else 0)), "lower", "upper"); op = {}
    for lv in cfg(m)["z"]: op[lv] = pickle.load(open(f"{WORK}/final_{m}_{lv}.pkl", "rb"))["open"]
    rough = np.stack([down(S, P[:, :3] + [dx, dy, 0]) for dx, dy in ((0, 0), (12, 0), (-12, 0), (0, 12), (0, -12))]); err = np.nanmin(np.abs(np.where(np.isnan(rough), 1e6, rough) - P[:, 2]), 0)
    dist = np.array([min(distance(points(x, y), g) for g in op.values()) for x, y in P[:, :2]])
    for k, name in ((0, "throws"), (1, "positions")):
        s = P[:, 3] == k; e = err[s]; res[name] = {"n": int(s.sum()), "floor<=20": round(float((e <= 20).mean()), 4), "in open": round(float((dist[s] <= 0).mean()), 4), "in open or <16": round(float((dist[s] <= 16).mean()), 4)}
        for q in np.nonzero(s & ((err > 20) | (dist > 16)))[0][:200]: res.setdefault("bad", []).append([*[float(v) for v in P[q, :3]], round(float(min(err[q], 9999)), 0), round(float(dist[q]), 0)])
    # plan against the radar mask
    for lv in cfg(m)["z"]:
        al = cv2.imread(f"{SITE}/assets/{m}-{'lower' if lv == 'lower' else 'radar'}.png", cv2.IMREAD_UNCHANGED)[..., 3] > 127; yy, xx = np.mgrid[0:1024, 0:1024]; X = ov["x"] + (xx + .5) * ov["s"]; Y = ov["y"] - (yy + .5) * ov["s"]
        g = op[lv]; r = contains_xy(g, X, Y); u = r | al; res[f"IoU {lv}"] = round(float((r & al).sum() / u.sum()), 4)
        if len(op) == 2:
            o = np.zeros_like(al)
            for v in op.values(): o |= contains_xy(v, X, Y)
            res[f"mask covered by both {lv}"] = round(float((o & al).sum() / al.sum()), 4)
        # share of the open area with model floor under it, and not under a cap
        q = np.c_[X[r], Y[r], np.full(r.sum(), 2e4)][::7]; z = down(S, q, 0); zc = down(cap, q, 0); res[f"floor under {lv}"] = round(float(np.isfinite(z).mean()), 4); res[f"covered by caps {lv}"] = round(float((np.isfinite(zc) & (zc >= z - 1)).mean()), 4)
    bad = res.pop("bad", []); print(m, json.dumps(res)); print("   off:", bad[:12], len(bad)); return res

if __name__ == "__main__":
    R = {m: main(m) for m in (sys.argv[1:] or MAPS)}
    json.dump(R, open(f"{REVIEW}/check.json", "w"), indent=1)
