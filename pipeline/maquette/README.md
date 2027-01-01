# Maquette models

Turns the exported CS2 maps into roofless scale models, one `models/<map>.js` per map.

## Run

    npm install                      # in this folder, once
    python -m venv F:/cs2-data/maquette/venv
    F:/cs2-data/maquette/venv/Scripts/pip install numpy scipy numba embreex shapely polars pyarrow pillow opencv-python-headless mapbox-earcut scikit-image
    set PY to F:/cs2-data/maquette/venv/Scripts/python.exe

    PY tracks.py mirage              # once per map: walked cells from the player tracks
    PY load.py mirage                # once per map: world.glb to a triangle soup
    sh run.sh mirage nuke            # plan, cut, finish, review pictures
    PY light.py mirage nuke          # what was cut off, for shade: models/<map>-light.js
    PY check.py                      # numbers for all finished maps
    PY sheet.py                      # contact sheets

Intermediate files go to `F:/cs2-data/maquette/work`, pictures and `check.json` to `F:/cs2-data/maquette/review`.
Set `NUMBA_NUM_THREADS` to use fewer cores. One map takes about a minute.

## Steps

| File | Does |
| --- | --- |
| `config.py` | Settings per map: level heights, boxes in radar pixels that part the levels, roofs to ignore, places to keep whole |
| `plan.py` | Open area from the radar mask, floor height from the tracks, cut height in steps, wall rims and sunken decks |
| `cut.py`, `clip.py` | Clips the real map along the plan, drops ceilings, wires, leaves and hidden faces, builds the walls, bakes the top-down colour |
| `finish.py`, `simplify.mjs`, `pack.mjs` | Grades colour, simplifies, bakes shade, compresses, writes the model |
| `light.py`, `light.mjs` | Packs what was cut off as invisible shadow casters, and a picture of how much sky each spot sees in the whole map. Run it again after a cut, or if the sun in `THEMES` (`app.js`) moves outside the angles in `suns()` |
| `view.mjs`, `view.html`, `zoom.sh` | Review pictures in headless Chrome |
| `check.py`, `unpack.mjs`, `sheet.py` | Decodes finished models and measures them; contact sheets |

## Model layout

Top nodes `upper` and, for nuke, train and vertigo, `lower`. Under each:

- `detail_1`: floors and prop tops with the baked picture. Shade is in the picture, vertex alpha is 1.
- `detail_2`: everything else, vertex colour, shade in alpha.
- `walls`: plaster sides, plus coloured backing behind the real wall faces.
- `caps`: pale wall rims. `decks`: the sunken tops between rooms.
