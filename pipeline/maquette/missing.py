"""Is anything of a map missing? `PY missing.py [<map>...]` compares the game's own list of pieces and objects with the exported map,
and every water surface over walkable ground with what the finished model draws. Run it after a game update or a new export."""
import glob, json, os, pickle, re, subprocess, sys
import numpy as np
from shapely import contains_xy
from common import WORK, glb_path, mapped
from load import Glb, SKIP, SKIPNODE
from material import CLI, GAME
import clutter

def ask(m, *more): return subprocess.run([CLI, "-i", f"{GAME}/maps/de_{m}.vpk", *more], capture_output=True, text=True, encoding="utf8", errors="replace", stdin=subprocess.DEVNULL).stdout

def check(m):
    have = " ".join(n.get("name", "") for n in Glb(glb_path(m)).g["nodes"]).lower(); pieces = set(re.findall(r"[\w/.-]+\.vmdl", ask(m, "--vpk_filepath", f"maps/de_{m}/worldnodes/n0.vwnod_c", "-a"))); things = set()
    for b in ask(m, "--vpk_filepath", f"maps/de_{m}/entities/default_ents.vents_c", "-b", "DATA").split("m_connections")[1:]:
        c, d = re.search(r'classname = "(\w+)"', b), re.search(r'\bmodel = .*?([\w/.-]+\.vmdl)', b)
        if c and d and re.match(r"prop_|func_", c[1]): things.add(d[1])
    assert pieces and things, f"cannot read de_{m}"; stem = lambda p: p.split("/")[-1][:-5]; lost = sorted(p for p in pieces | things if stem(p).lower() not in have and not SKIPNODE.match(stem(p)))       # SKIPNODE: walls of other game modes
    if clutter.places(m): lost = [p for p in lost if "_clutter" not in p]       # cut.py draws these itself
    seen = []
    for p in lost:      # what no one can see does not count, and water is looked at below
        mats = set(re.findall(r"[\w/.-]+\.vmat", ask(m, "--vpk_filepath", p + "_c", "-b", "RERL"))); mats = {a for a in mats if not SKIP.search(a.split("/")[-1]) and "/tools/" not in a and "materials/tools" not in a and "water" not in a and "fountain" not in a}
        if mats: seen.append(f"{p} ({', '.join(sorted(a.split('/')[-1] for a in mats))})")
    info = json.load(open(f"{WORK}/mats_{m}.json")); z = mapped(f"{WORK}/soup_{m}.npz"); M = np.asarray(z["M"]); L = [(f.rsplit("_", 1)[1][:-4], pickle.load(open(f, "rb"))["open"], np.load(f.replace("final_", "cut_")[:-4] + ".npz")) for f in glob.glob(f"{WORK}/final_{m}_*.pkl")]; dry = []
    for i, a in enumerate(info):
        if a["kind"] != "water": continue
        c = np.asarray(z["P"][np.nonzero(M == i)[0]]).mean(1)
        if len(c) and not any(((z2["M"] == i) & z2["wet"]).any() for _, _, z2 in L) and any(contains_xy(o, c[:, 0], c[:, 1]).any() for _, o, _ in L): dry.append(a["name"])
    wet = {a["name"].split("/")[-1] for i, a in enumerate(info) if a["kind"] == "water" and (M == i).any()}
    print(m, len(pieces), "pieces,", len(things), "models of objects,", "water:", ", ".join(sorted(wet)) or "none in the game", "|", "nothing missing" if not seen and not dry else "MISSING:", *seen, *[d + " is not drawn" for d in dry], flush=True); return not seen and not dry

if __name__ == "__main__": sys.exit(not all([check(m) for m in sys.argv[1:] or "mirage dust2 inferno nuke ancient anubis cache overpass train vertigo".split()]))
