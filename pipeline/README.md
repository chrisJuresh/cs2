# How the site data was made

These are copies of the scripts, kept for reference. The site itself only needs `index.html`, `style.css`, `app.js`, `data.js`, `assets/` and `img/`.
They use fixed paths from the machine they ran on, so edit those before rerunning.

Order: `extract.py` (raw match archives to throws) > `positions.py` > `lineups.py` > `build.py` > `render/render.mjs <map>` (pictures) > `facts.py` and `sheet.py` (review material) > wording in `names/*.json` > `recount.py` > `assemble.py` (writes `data.js`).
Checks: `physics.py` (aim angles against the flight path), `recheck.py` (separate recount of the stats), `render/ui_all.mjs` (opens every view and lineup).

Needs Python with polars, numpy, scipy and pillow; Node with puppeteer-core, three and three-mesh-bvh; Source 2 Viewer CLI to export maps and radars from a CS2 install.

To correct a callout or aim tip, edit it in `data.js` directly, or in `names/<map>.json` and rerun `assemble.py`.

## Data and terms
Match data: weyoung-open-lab/cs2-s-tier-demos on GitHub, 5,477 maps from 65 S-tier events. Its terms allow non-commercial research and teaching only, and not profiling or contacting players.
Map pictures, radars and icons come from the local CS2 install and belong to Valve. Keep this site private and non-commercial.
