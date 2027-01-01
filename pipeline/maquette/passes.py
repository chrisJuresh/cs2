"""How much light goes through each material, and which ones glow. The maps paint most of their glass on solid panes, so the name has to tell."""
import re
import numpy as np
WIRES = r"wire(?!_0)|cable|rope|antenna|clothes_?line|birds?_|pigeon|"
# Checked against the textures: many things called window are trim, shutters or frames (window_a_diffuse, kasbah_windows, window_6x10, window_002, warehouseskylight), and fences whose bars are modelled need nothing.
PANES = r"sheet_glass|glassblock|nuke_skylight|glasswindow|window_old_industrial_01(?!.*(painted|frame))|factory_glass|station_glass|window_illum|safety_glass"
PARTLY = r"dust_windows_01|glass_stained|italy_windows_glass|window_4x[68]_square|window_001b"       # panes with frames, curtains or lattice in one picture
NOT_PANES = r"frame|sill|shutters|bare|brick|parked|vehicle|bus_|trike|train_loco"
CLOTH = r"cloth|tarp|awning|curtain|fabric|canvas|polycarbonate"
DAY = r"window_illum_backing|glass.*selfillum|glassblock.*selfillum|lit_sky"          # panes that shine as if daylight stood behind them
LAMPS = r"(light|lamp|fixture|bulbs?|fluorescent|flourescent|emitter).*(_on\b|_on_|_lit|emitter|selfillum)|controlroom_light|building_windows_\d+_on"

def through(info, drop="$^"):
    """0 stops all light, 1 stops none; -1 is not there at all."""
    o = []
    for i in info:
        n, k, a = i["name"], i["kind"], i["alpha"]
        if k in ("skip", "overlay") or re.search(WIRES + drop, n, re.I) and not re.search("blend|spool|drum|fence", n, re.I): o.append(-1.); continue
        pane = re.search(PANES, n, re.I) and not re.search(NOT_PANES, n, re.I)
        if k == "glass": t = .65 if re.search("frost|stain|plastic|dirty", n, re.I) else .85
        elif k == "water": t = 0.
        elif k in ("mask", "foliage", "blend") and a < .98: t = max(1 - a, .5 if pane else 0)
        elif pane: t = .25 if "opaque" in n.lower() else .5
        elif re.search(PARTLY, n, re.I): t = .3
        elif re.search(CLOTH, n, re.I): t = .2
        else: t = 0.
        o.append(t)
    return np.array(o, np.float32)

def glow(info):
    """Two columns: daylight panes and lamps, as brightness."""
    return np.array([[.9 if re.search(DAY, i["name"], re.I) else 0, 1.5 if re.search(LAMPS, i["name"], re.I) and not re.search(DAY, i["name"], re.I) else 0] for i in info], np.float32)
