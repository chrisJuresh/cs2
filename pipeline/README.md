# How the site data was made

These are copies of the scripts, kept for reference. The site itself only needs `index.html`, `style.css`, `app.js`, `data.js`, `spots.js`, `practice.cfg`, `assets/` and `img/`.
They use fixed paths from the machine they ran on, so edit those before rerunning.

Order: `extract.py` (raw match archives to throws) > `positions.py` > `lineups.py` > `build.py` > `render/render.mjs <map>` (pictures) > `facts.py` and `sheet.py` (review material) > wording in `names/*.json` > `recount.py` > `assemble.py` (writes `data.js`).
Checks: `physics.py` (aim angles against the flight path), `recheck.py` (separate recount of the stats), `render/ui_all.mjs` (opens every view and lineup).

Needs Python with polars, numpy, scipy and pillow; Node with puppeteer-core, three and three-mesh-bvh; Source 2 Viewer CLI to export maps and radars from a CS2 install.

To correct a callout or aim tip, edit it in `data.js` directly, or in `names/<map>.json` and rerun `assemble.py`.

## Where the data is kept
Everything the scripts read or produced is in `F:\cs2-data`. Run the scripts from there, because they use relative paths:
- `data/raw`: the ten raw match archives (about 17 GB). `data/sums_*.txt` has their published checksums.
- `data/clean`: the summary tables. The rest of `data` is what the scripts produced.
- `vrf`: Source 2 Viewer, the ten exported maps (`glb`, about 15 GB) and the radars (`out`).
- `code`, `render`: working copies of the scripts. `requirements.txt` lists the Python packages.

## Data and terms
Match data: weyoung-open-lab/cs2-s-tier-demos on GitHub, 5,477 maps from 65 S-tier events. Its terms allow non-commercial research and teaching only, and not profiling or contacting players.
Map pictures, radars and icons come from the local CS2 install and belong to Valve. Keep this site non-commercial.

## The "Open in CS2" button
`Start Opening Book.cmd` runs `helper/opening-book.ps1`, which serves the site at `http://localhost:8377` and passes a lineup to the game. It needs Windows, Steam and CS2, and nothing else installed.

- It answers this PC only, accepts requests only from its own page, and builds every game command itself from checked numbers.
- It starts CS2 with `-insecure`, because CS2 opens its command port only in that mode. That copy can't join VAC servers, so restart CS2 before queueing online.
- CS2 opens that port to the whole network, so the helper sets a new random password every time it starts the game.
- The public site doesn't show the button.
- `spots.js` holds a teleport spot for every lineup that the game accepted. After changing lineups, run `check_spots.py` against a game the helper started, then `make_spots.py`. Without this, about a third of the spots put you inside a wall.
