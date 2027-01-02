"""Small things strewn over the ground: grass, fallen leaves, rubble. The game keeps them apart from the rest of the map, as a few
models and a long list of places, and the exported world.glb leaves them out. `PY clutter.py` lists what each map has."""
import glob, json, os, re, subprocess, sys
import numpy as np
from common import K, ROOT, glb_path
from load import Glb, describe
from material import CLI, GAME, Surfaces, small

def node(m, *more):
    return subprocess.run([CLI, "-i", f"{GAME}/maps/de_{m}.vpk", *more], capture_output=True, text=True, encoding="utf8", errors="replace", stdin=subprocess.DEVNULL).stdout

def turn(q):
    """Rotations out of the game's packed form: x in 11 bits, y and z in 10 each, the sign of w in the last."""
    q = q.astype(np.int64) & 0xffffffff; x, y, z = (q & 2047) * 2 / 2047 - 1, (q >> 11 & 1023) * 2 / 1023 - 1, (q >> 21 & 1023) * 2 / 1023 - 1; w = np.sqrt(1 - np.minimum(.999999, x * x + y * y + z * z)) * np.where(q >> 31, -1, 1)
    x, y, z, w = np.stack([x, y, z, w]) / np.sqrt(x * x + y * y + z * z + w * w)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)

def places(m):
    """[(model, positions, scales, rotations)]"""
    t = node(m, "--vpk_filepath", f"maps/de_{m}/worldnodes/n0.vwnod_c", "-b", "DATA"); f = re.search(r"m_clutterSceneObjects = (\[  \]|\s*\n\t\[.*?\n\t\])", t, re.S); assert f, f"cannot read the objects of {m}"; t = f[1]; out = []
    for b in re.split(r"\n\t\t\{", t)[1:]:
        g = lambda n: np.array([float(v) for v in re.findall(r"-?\d+\.?\d*(?:e[-+]?\d+)?", re.search(n + r" = \s*\[(.*?)\n\t\t\t\]", b, re.S)[1])])
        p = g("m_instancePositions").reshape(-1, 3); s, q = g("m_instanceScales"), g("m_InstanceOrientations32"); assert len(p) == len(s) == len(q); out.append((re.search(r'm_renderableModel = .*?([\w.-]+)\.vmdl', b)[1], p, s, turn(q)))
    return out

def read(m):
    """Its materials and triangles in the form of load.py's soup, or None for a map that has no clutter."""
    L = places(m)
    if not L: return None
    d = f"{os.path.dirname(glb_path(m))}/clutter"; D = f"{d}/maps/de_{m}/worldnodes"
    if not glob.glob(f"{D}/*.glb"): os.makedirs(d, exist_ok=True); node(m, "-q", "-f", f"maps/de_{m}/worldnodes/n0_lr0_clutter", "-e", "vmdl_c", "-d", "--gltf_export_format", "glb", "--gltf_export_materials", "--gltf_export_extras", "--threads", "2", "-o", d)
    mats, info, at, z = [], [], {}, {k: [] for k in ("P", "U", "U2", "B", "V", "M")}
    for name, p, s, R in L:
        G = Glb(f"{D}/{name}.glb"); g = G.g
        for n in g["nodes"]:
            if "mesh" not in n: continue
            for q in g["meshes"][n["mesh"]]["primitives"]:
                a = g["materials"][q["material"]]
                if a["name"] not in at: at[a["name"]] = len(mats); mats.append(a); info.append(describe(a, g))
                v = G.acc(q["attributes"]["POSITION"]).astype(np.float32)[:, [2, 0, 1]] / K; t = G.acc(q["indices"]).ravel().astype(np.int64).reshape(-1, 3); c = len(p); f = len(t)
                X = np.einsum("nij,vj->nvi", R, v) * s[:, None, None] + p[:, None]; u = G.acc(q["attributes"]["TEXCOORD_0"]).astype(np.float32)[t]; rep = lambda a: np.broadcast_to(a, (c, *a.shape)).reshape(-1, *a.shape[1:])
                z["P"].append(X[:, t].reshape(-1, 3, 3).astype(np.float32)); z["U"].append(rep(u)); z["U2"].append(rep(u)); z["B"].append(np.zeros((c * f, 3, 4), np.uint8)); z["V"].append(np.full((c * f, 3, 4), 255, np.uint8)); z["M"].append(np.full(c * f, at[a["name"]], np.int16))
    S = Surfaces(info, mats, D); S.src.update({i["img"]: small(f"{D}/{i['img']}") for i in info if i["img"]}); return S, {k: np.concatenate(v) for k, v in z.items()}

if __name__ == "__main__":
    for m in sys.argv[1:] or "mirage dust2 inferno nuke ancient anubis cache overpass train vertigo".split(): L = places(m); print(m, len(L), "kinds,", sum(len(p) for _, p, _, _ in L), "pieces", flush=True)
