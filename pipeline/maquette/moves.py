"""python moves.py <map>... : where the game has rain, steam, mist, drips and dust in the air, read from the map's own particle systems.
Adds `moves` to models/<map>-light.js. Run after light.py (which writes that file anew). Takes a few seconds."""
import sys, re, json, pickle, subprocess, numpy as np
from common import *
from config import cfg
from plan import Grid
from shapely import distance, points as dots
from shapely.ops import nearest_points
from bounce import VPK, VRF

CUT = 150.                          # the model's walls end about here above the floor, so rain begins there and steam from a high chimney is left out
# name of the game's effect: kind, how many, how far around it, how high, size
KIND = [(r"rain_volume", ("rain", 26, (64, 64), CUT, 1)), (r"rain_edge_sparse_longdrop", ("rain", 16, (100, 3), CUT, 1)), (r"rain_edge_sparse\.", ("rain", 12, (90, 3), CUT, 1)), (r"rain_edge\.", ("rain", 30, (70, 3), CUT, 1)),
        (r"rain_small_edge", ("rain", 9, (32, 2), CUT, 1)), (r"rain_single_drip\.", ("drip", 2, (1, 1), CUT, 1)), (r"water_drip", ("drip", 5, (40, 40), 120, 1)),
        (r"steam_vertical_large", ("steam", 16, (14, 14), 170, 52)), (r"steam_rising|steam_short|bunker_steam", ("steam", 12, (8, 8), 110, 34)), (r"waterfall", ("mist", 12, (26, 14), 34, 30)), (r"dust_emote|dust_fog", ("dust", 46, (90, 90), 130, 1))]

def main(m):
    t = subprocess.run([VRF, "-i", f"{VPK}/de_{m}.vpk", "--vpk_filepath", f"maps/de_{m}/entities/default_ents.vents_c", "-b", "DATA"], capture_output=True, text=True, encoding="utf8", errors="replace").stdout
    L = {}
    for lv in cfg(m)["z"]: p = pickle.load(open(f"{WORK}/plan_{m}_{lv}.pkl", "rb")); L[lv] = (pickle.load(open(f"{WORK}/final_{m}_{lv}.pkl", "rb"))["open"], Grid(p["ov"]), p["F"])
    out = {lv: [] for lv in L}
    for b in re.split("m_connections", t):
        if 'classname = "info_particle_system"' not in b: continue
        g = lambda n: (re.findall(rf"(?m)^\s*{n} = (.+)$", b) or [""])[-1]; v = lambda n: [float(x) for x in re.findall(r"-?[\d.]+(?:e-?\d+)?", g(n))]
        name = g("effect_name"); hit = next((k for r, k in KIND if re.search(r, name)), None)
        if not hit: continue
        o, yaw = v("origin"), v("angles")[1]; kind, n, (a, c), high, size = hit; best = None
        for lv, (op, G, F) in L.items():
            i, j = G.ij(np.array([o[0]]), np.array([o[1]])); i, j = int(i[0]), int(j[0])
            if not (0 <= j < F.shape[0] and 0 <= i < F.shape[1]) or distance(op, dots(o[0], o[1])) > 20: continue
            f = F[max(j - 1, 0):j + 2, max(i - 1, 0):i + 2]; f = float(F[j, i]) if np.isfinite(F[j, i]) else float(np.nanmedian(f)) if np.isfinite(f).any() else None
            if f is not None and o[2] - f > -60 and (best is None or o[2] - f < best[1]): best = (lv, o[2] - f, f)
        if not best: continue
        lv, h, f = best
        if kind in ("steam", "mist"): q = nearest_points(L[lv][0].buffer(-size * .55), dots(o[0], o[1]))[0]; o[0], o[1] = (q.x, q.y) if np.hypot(q.x - o[0], q.y - o[1]) < 60 else o[:2]  # pipes and falls sit in the wall: their cloud stands in front of it
        if kind in ("steam", "mist") and h > 90: continue     # above the cut walls
        if kind in ("rain", "drip"): high = min(high, max(h, 60))
        z = o[2] if kind in ("steam", "mist") else f
        out[lv].append([kind, n, *(round(x, 1) for x in (o[0], o[1], z)), a, c, round(yaw % 360), round(high), size])
    p = f"{SITE}/models/{m}-light.js"; s = open(p, encoding="utf8").read(); i = s.index("]=") + 2; d = json.loads(s[i:].rstrip().rstrip(";")); d.pop("moves", None); out = {k: v for k, v in out.items() if v}
    if out: d["moves"] = out
    open(p, "w", encoding="utf8", newline="\n").write(s[:i] + json.dumps(d, separators=(",", ":"), ensure_ascii=False) + ";\n"); print(m, {k: {q: sum(1 for e in v if e[0] == q) for q in {e[0] for e in v}} for k, v in out.items()}, flush=True)

if __name__ == "__main__":
    for m in sys.argv[1:]: main(m)
