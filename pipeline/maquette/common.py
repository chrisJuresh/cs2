"""Paths and small shared helpers."""
import json, os, re, zipfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.normpath(os.path.join(HERE, "..", ".."))
ROOT = "F:/cs2-data"
OUT = f"{ROOT}/maquette"
# two jobs at once: give each its own folders
WORK = os.environ.get("MAQUETTE_WORK", f"{OUT}/work")
REVIEW = os.environ.get("MAQUETTE_REVIEW", f"{OUT}/review")
MAPS = ["ancient", "anubis", "cache", "dust2", "inferno", "mirage", "nuke", "overpass", "train", "vertigo"]
K = 0.0254

def site_data():
    s = open(f"{SITE}/data.js", encoding="utf8").read()
    return json.loads(s[s.index("{"):s.rindex("}") + 1])

def glb_path(m):
    return f"{ROOT}/vrf/glb/{m}/maps/de_{m}/world.glb"

def mapped(path):
    """The arrays of an uncompressed .npz file, read from disk as they are used, so big maps do not fill the memory."""
    out = {}
    with zipfile.ZipFile(path) as z, open(path, "rb") as f:
        for i in z.infolist():
            f.seek(i.header_offset + 26); a, b = np.frombuffer(f.read(4), np.uint16); f.seek(i.header_offset + 30 + int(a) + int(b)); v = np.lib.format.read_magic(f); shape, order, t = (np.lib.format.read_array_header_1_0 if v == (1, 0) else np.lib.format.read_array_header_2_0)(f)
            out[i.filename[:-4]] = np.memmap(path, t, "r", f.tell(), shape, "F" if order else "C")
    return out

def day(m, steps=0):
    """Where the sun stands over a map, from DAY in looks.js: (way, height) in degrees for CT and for T; 0 is south, 90 east. The same sums as sunAt there. steps: that many places on its way from one to the other instead."""
    d = json.loads(re.search(r"const DAY = (\{.*\});", open(f"{SITE}/looks.js", encoding="utf8").read())[1])[m]; late = d["time"] - 12; h = np.radians(np.linspace(-late, late, steps or 2) * 15); t = np.radians(d["noon"])
    at = list(zip((-d["turn"] - np.degrees(np.arctan2(np.sin(h), np.cos(t) * np.cos(h)))).tolist(), np.degrees(np.arcsin(np.sin(t) * np.cos(h))).tolist())); return at if steps else dict(ct=at[0], t=at[1])
