"""Per-map settings. z = walked height range of each level."""
from shapely.geometry import box
BASE = {m: {"z": {"upper": (-1e5, 1e5)}} for m in ("ancient", "anubis", "cache", "dust2", "inferno", "mirage", "overpass")}
BASE["nuke"] = {"z": {"upper": (-495, 1e5), "lower": (-1e5, -495)}}
BASE["train"] = {"z": {"upper": (-50, 1e5), "lower": (-1e5, -50)}}
BASE["vertigo"] = {"z": {"upper": (11700, 1e5), "lower": (-1e5, 11700)}}
# roof: boxes in radar pixels where tracks above a height are people on a roof that we cut away
BASE["nuke"].update(dark=85, roof={"upper": [((416, 448, 536, 612), -300), ((636, 492, 700, 532), -300), ((536, 536, 566, 590), -300), ((556, 628, 622, 675), -300)]})
BASE["nuke"].update(whole={"upper": [(424, 584, 445, 622)]}, cutout={"upper": [(565, 325, 606, 372)]}, only={"lower": [(565, 325, 606, 402), (470, 398, 760, 780)]})
# lit: water with lamps under it, its light in the room (linear colour)
BASE["overpass"].update(sway=r"balloon")
BASE["overpass"].update(leaves=4500)      # ivy on most walls: fewer, larger leaves keep it quick to draw
BASE["nuke"].update(lit=(.05, .42, .50))
BASE["train"].update(only={"upper": [(312, 303, 440, 578), (314, 575, 344, 630), (380, 575, 436, 636)]}, cutout={"upper": [(350, 357, 393, 434)], "lower": [(312, 303, 343, 577), (343, 452, 434, 577)]},
                     seenonly={"lower": [(343, 262, 434, 362)]}, float=True, tris=95000)
BASE["vertigo"].update(only={"upper": [(120, 150, 830, 405), (247, 405, 830, 583), (150, 583, 367, 648), (240, 640, 274, 702), (388, 575, 500, 612), (428, 605, 500, 655), (500, 420, 830, 565), (500, 565, 535, 700), (500, 700, 562, 785), (500, 785, 830, 830), (690, 700, 830, 785), (632, 565, 830, 700)],
                             "lower": [(148, 386, 376, 612), (150, 583, 497, 870), (376, 370, 665, 565), (376, 565, 480, 700), (535, 565, 632, 705), (562, 700, 690, 785)]}, float=True)
BASE["cache"].update(patch={"upper": [([(473, 446, 537, 484)], 1)]})
BASE["train"].update(whole={"lower": [(488, 734, 640, 832)]}, tris=84000, debris=26)
# over: where a floor lies over a lower one and the upper one is the one to show: corners in map units and its height
BASE["overpass"].update(over=[([(-2085, -715), (-1976, -955), (-2085, -955)], 394)])       # the park's edge above the connector
def cfg(m): return BASE[m]
