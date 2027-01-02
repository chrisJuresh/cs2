# Maquette models

Turns the exported CS2 maps into roofless scale models, one `models/<map>.js` per map.

## Run

    npm install                      # in this folder, once
    python -m venv F:/cs2-data/maquette/venv
    F:/cs2-data/maquette/venv/Scripts/pip install numpy scipy numba embreex shapely polars pyarrow pillow opencv-python-headless mapbox-earcut scikit-image
    set PY to F:/cs2-data/maquette/venv/Scripts/python.exe

    PY tracks.py mirage              # once per map: walked cells from the player tracks
    PY load.py mirage                # once per map: world.glb to a triangle soup with its colours (run again if material.py changes)
    sh run.sh mirage nuke            # plan, cut, paint the walls, finish, review pictures
    PY light.py mirage nuke          # what was cut off, for shade: models/<map>-light.js
    PY light.py mirage --every       # the same for a sun from anywhere: models/<map>-suns.js
    PY glow.py mirage nuke           # lamps that look switched on, added to the same file
    PY moves.py train overpass       # rain, steam, mist, drips and dust where the game has them, added to the same file
    PY bounce.py mirage              # bounced daylight and lamp light, added to the same file (slow, see below)
    PY unfold.py mirage nuke          # a flat place for every triangle, for stored light: models/<map>-unfold.js
    PY check.py                      # numbers for all finished maps
    PY sheet.py                      # contact sheets

Intermediate files go to `F:/cs2-data/maquette/work`, pictures and `check.json` to `F:/cs2-data/maquette/review`.
Set `MAQUETTE_WORK` and `MAQUETTE_REVIEW` to put them elsewhere, and `NUMBA_NUM_THREADS` to use fewer cores. Loading a map takes two to
eight minutes and about 1 GB of memory, the rest about two minutes and 3 GB.

The exporter keeps only one colour texture per material. `load.py` takes the others (second and third layers, height maps, tint masks) from
the installed game once, read only, and keeps small copies in `work/texcache`. Set `CS2_GAME` if the game's `csgo` folder is not in the
usual place.

## Steps

| File | Does |
| --- | --- |
| `config.py` | Settings per map: level heights, boxes in radar pixels that part the levels, roofs to ignore, places to keep whole |
| `material.py` | Works out the colour of the game's materials like its shaders do: blended layers by painted weight and height, colour correction, tints, tint masks, painted vertex colour, one shared worn picture over all layers, water over its bed with the algae, leaves and foam that float on it. The formulas are those of the shaders in ValveResourceFormat. Mind which colours the game converts to linear light: a texture tint and the water's decay colour are used as they are stored |
| `load.py` | The exported map as loose triangles: shape `P`, both texture positions `U` and `U2`, blend paint `B`, vertex paint `V`, material `M`, averaged colour `C` |
| `plan.py` | Open area from the radar mask, floor height from the tracks (`cut.py` tidies it: gaps, islands and ragged edges where one floor lies over another), cut height in steps, wall rims and sunken decks |
| `cut.py`, `clip.py` | Clips the real map along the plan, drops ceilings, wires, leaves and hidden faces, builds the walls, bakes the top-down colour |
| `paint.py` | The top-down picture from the full materials, with decals in their own blend modes, low plants on the floor and the bed seen through water |
| `leaves.py` | Ivy, hanging plants and bushes as small folded leaves with the colour of the game's pictures, and falling water. Walls are cut low, so what grows on one comes down with its top |
| `facing.py` | The cut keeps real wall faces only close to the edge of the open area. Where the wall stands further back one sees the flat backing, so it gets the colours of the real wall behind it, as a picture (`detail_3`), with the signs and stains on it. It reaches down to the floor of a pool or pit. The outside of an upper storey gets it too where it looks over the storey below, if most of it has a real wall behind it |
| `apart.py` | Used by `finish.py`. Two faces in the same place flicker while the map moves, so every such face is moved a hair out of the other's plane. Painted backing that shares a plane with the cut steps back a hair. `node test/flicker.mjs` in `../scene` measures what is left |
| `finish.py`, `simplify.mjs`, `pack.mjs` | Grades colour, simplifies (the loose stones that make up a floor always stay), repairs holes in floors, bakes shade, compresses, writes the model |
| `light.py`, `light.mjs` | Packs what was cut off as invisible shadow casters, and a picture of how much sky each spot sees in the whole map. Run it again after a cut, or for a map whose sun moves (`DAY` in `looks.js`, read by `day()` in `common.py`), and then `glow.py`, `moves.py` and `bounce.py` too. `--every` writes only the shadow casters, for a sun from any direction, to `models/<map>-suns.js`, for `lighting.html`: run that after a cut too |
| `clutter.py` | Grass, fallen leaves and rubble strewn over the ground. The game stores them as a list of places that the exported map leaves out; `cut.py` paints them onto the floor. Only Cache has any (67,000 pieces) |
| `missing.py` | `PY missing.py` compares every piece, object and water surface in the game's files with the exported map and the finished model, and names what is not there. Run it after a game update or a new export. Overpass has no water: Valve drained its canal and fountain on 13 November 2024 |
| `windows.py` | Finds real windows in the walls, and stretches where the map has only a railing, a ledge or a drop, so that `cut.py` leaves them open or low. `PY windows.py <map>` lists them |
| `passes.py` | Which materials let light through: glass, fences, grates, leaves. Used by `light.py`, `bounce.py` and `windows.py` |
| `bounce.py`, `bounce.mjs` | Follows light through the whole real map: sky, sunlight off its surroundings for the sun of either side, and the map's own lamps. Stored as small pictures per level, for floors and for walls facing four ways. Dim halls are lifted a little, as eyes would, and passages with next to no light get a trace of daylight so that nothing is black |
| `moves.py` | Reads the map's own particle systems: where roofs leak, pipes steam, falls throw up mist and dust hangs in the light. Only what is near the walkable area and below the cut walls. Maps without any are left as they are |
| `glow.py`, `glow.mjs` | The shining parts of lamps, and where each needs a halo. Fittings on and in the walls only, not the lit rooms behind sealed windows. Lamps the model hides (under a floor, in a ceiling, on the back of a wall) are left out. Also the spot of every candle flame (the wax under it shines at the rim and is dark at the foot), and up to three flat sides around each lamp, so that its halo lies on walls and floors instead of being cut off by them |
| `unfold.py`, `unfold.mjs` | Lays all triangles of a map out flat in one 4096 x 4096 picture without overlap, so that the viewer can work out the light once and keep it. Reads the finished model through the viewer's own reader, leaves it unchanged, then checks the result the same way and draws it to `review/unfold_<map>.png`. A leaf gets two texels, falling water none. Triangles too thin to be lit in their own place take the light of the surface beside them (`--mend` does only that step, on finished files). `--check` only checks. Takes up to 2 GB a map. The field `of` says which model a layout belongs to |
| `view.mjs`, `view.html`, `zoom.sh` | Review pictures in headless Chrome |
| `check.py`, `unpack.mjs`, `sheet.py` | Decodes finished models and measures them; contact sheets |

## Order

`light.py` writes the light file from scratch, so run `glow.py`, `moves.py` and `bounce.py` after it. A new cut needs all three again; a change of
colour alone needs only `facing.py` and `finish.py`. `unfold.py` comes last and must run again whenever `models/<map>.js` is written, also after `finish.py`
alone, because it refers to the vertices of that file by number. The finished light uses 510 rays a spot, in three parts that can run side by side (about 1 GB each):

    PY bounce.py mirage --rays 170 --part 0      # and --part 1, --part 2
    PY bounce.py mirage --parts 3                # averages the parts and packs them

## Model layout

Top nodes `upper` and, for nuke, train and vertigo, `lower`. Under each:

- `detail_1`: floors and prop tops with the baked picture. Shade is in the picture, vertex alpha is 1.
- `detail_2`: everything else, vertex colour, shade in alpha.
- `water`: flat sheets over the baked picture, which already holds the bed seen through the water. The viewer adds ripples, sky and sun (`pipeline/scene/src/water.js`). Only where a map has water.
- `leaves`: plants on and along the walls. They cast shade but never count as a floor.
- `falls`: falling water; the vertex colour says how high in the fall and how much water. The viewer draws the streaks. On maps with `lit` in `config.py` (Nuke's pool) the vertex colour of `water` is 0 and it shines by itself.
- `detail_3`: the backing where it shows, with its own picture of the real wall behind it, shade in alpha.
- `walls`: plaster sides, plus the backing that stays hidden behind real wall faces.
- `caps`: pale wall rims. `decks`: the sunken tops between rooms.
