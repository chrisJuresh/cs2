"""Paths and small shared helpers."""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.normpath(os.path.join(HERE, "..", ".."))
ROOT = "F:/cs2-data"
OUT = f"{ROOT}/maquette"
WORK = f"{OUT}/work"
REVIEW = f"{OUT}/review"
MAPS = ["ancient", "anubis", "cache", "dust2", "inferno", "mirage", "nuke", "overpass", "train", "vertigo"]
K = 0.0254

def site_data():
    s = open(f"{SITE}/data.js", encoding="utf8").read()
    return json.loads(s[s.index("{"):s.rindex("}") + 1])

def glb_path(m):
    return f"{ROOT}/vrf/glb/{m}/maps/de_{m}/world.glb"
