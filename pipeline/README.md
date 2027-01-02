# How the site data was made

These are copies of the scripts, kept for reference. The site itself only needs `index.html`, `style.css`, `app.js`, `data.js`, `spots.js`, `callouts.js`, `practice.cfg`, `assets/`, `img/` and `clips/`.
They use fixed paths from the machine they ran on, so edit those before rerunning.

Order:
1. `extract.py`: raw match archives to throws. `frames.py`: the same archives to player tracks (8 a second, first 75 seconds) and smokes.
2. Matches: `fetch_raw.py` downloads the whole S-tier set and checks every archive. `server/fetch.py` gets the other good matches, `server/trim.py` cuts them down, and `ingest.py <name> <file>...` reads tracks, smokes, kits, throws and rounds from one in a single pass. `tiers.py` tells whether players in a group of matches stand in the same places as at top events; matches with no ranked team do not, so they are left out. `all_tables.py` joins everything and drops games that are there twice. `server/recount.sh` runs all the steps below in order, and `server/views.sh` the views from the dots.
   Positions: `contact_prep.py`, then `contact.mjs <map>` finds the first enemy each player could see, checked against the map's walls and live smokes. `contact.mjs` remembers the rounds it has looked at, so new matches are quick to add; `seen.py` gathers them. `contacts.py` groups those moments into positions: a place is a number when the first enemy is met from it in 7% of rounds looking roughly the same way. `wide.py` adds the places that are watched from several angles or mostly held: CTs play them in 20% of rounds, or the first enemy is met there in 7% without mostly running through; for Ts the first enemy is met there in 7%, or in 5% by someone who was there already. A new one also has to be judged worth showing in `reviewed.json`, because ground between two good spots passes the count too. `played.py` counts the same for half buys, ecos and pistol rounds, and `buys.py` uses it. There is no limit on how many. A recount can give a place another number: `moved.py` notes the old ones, so shared links still open it. A spot that is still there keeps its number. `paths.py` picks a real player's path for each one. `peeks.py` picks the one to film: the most common kind of peek from that spot, with the gun its holders usually have, and the usual smokes up. `poscams.mjs <map> peek`, then `PEEK=1 python code/capture_pos.py <map>`, `cut_pos.py` and `pictures.py peek <map>` turn it into the clip.
   `wide.py <maps>`, then `wide.py --join`, adds the places that step misses because players there look more than one way, numbered from 200. Run it after `tracks.py`, and again whenever `contacts.py` has run. Their names in `data/names2/<map>.json` hold the place as `at`.
3. Lineups: `spawns.py`, then `library.py` keeps every grenade that at least 3 pros repeated, with at least 4 throws. Two are merged only when they land in the same place and are thrown from within 45 units. `newlineups.py <data.js>` lists lineups pros repeat that the site does not have yet.
4. `site.py` joins the two and `namesheet.py` makes the numbered sheets used to name places in `data/names2/<map>.json`. `namemap.py <map>` draws and lists the spots that still need a name, and `putnames.py` checks and saves them. Names are tied to the numbering, so later steps start from the frozen copy `data/site2.frozen.json`.
5. `reps.py` picks the steadiest real example of every lineup and writes `data/site3.json`, the exact release point and speed to copy (`release.json`) and up to three spare examples (`alts.json`). `landcams.mjs` and `standcams.mjs` find camera spots.
6. Recording, with CS2 open and not minimised. `cs2.py` swaps in high video settings; call its `restore()` once CS2 is closed to put the player's own back.
   - `record_all.sh <maps>` throws every lineup (`capture.py`) and walks every position (`capture_pos.py`). The game logs each release and landing, so each throw is corrected and repeated until it leaves the pro's release point.
   - `exact.py` is for throws that miss, or that need the crosshair to turn. `rawthrows.py` pulls the pro's place and view 64 times a second from the raw archives. `exact.py` works out from that how the throw was really made, practises it with the crosshair held still, corrects the aim, run and timing from what the game logs, and saves the result in `exact.json`. `exactfilm.py` then films it. Lineups in `exact_use.json` always use these takes.
     What used to go wrong: crouched jump throws were labelled standing (`stance.py` tells them apart by the height the grenade leaves at); a throw at the top of a jump is not a normal jump throw; some throws are made from a ladder, or with a strafe key held into a wall; and smokes that stop dead in the air were thrown onto a burning molotov (`firesmokes.json`), so they need a fire there. A molotov that has not landed after 2 seconds goes off in the air, in real games too.
   - `cut_all.sh <site folder> <maps>` can run beside it. It ties each video to its log (`sync.py`), finds Steam pop-ups (`toasts.py`), scores the landings (`results.py`) and cuts pictures and clips (`cut.py`, `cut_pos.py`).
   - Then `results.py`, copy `misses.json` to `misses1.json`, and `retry_all.sh <maps>` retakes what missed or was spoiled, using the spare examples. `cut_retry.sh <site folder>` cuts those and rebuilds the data.
   - A round starts with doors shut and glass whole, but pros have usually been through. Copy `misses.json` to `misses2.json` and `open_all.sh` tries what is left with everything open; `cut_retry.sh` cuts those too.
   - `together.py` writes `data/together.json`: which CT spots are usually one or the other, how often each area is covered, and how often a T at a spot is alone, with one teammate or with more. Run it after `contacts.py`.
   - `links.py` writes `data/links/<map>.json`, the faint lines on the map for every kind of buy: where a CT goes when help is needed elsewhere, and T spots often filled at the same moment. Run it after `tracks.py <tar>...` (everyone's place for the whole round), `buys.py` and `together.py --buys`. The top of the file says which moves count.
   - `holds.py` writes `data/holds/<map>.json`, the small dots: spots held early, later and after the plant that no numbered position covers. Their names are in `data/holdnames/<map>.json`. Run it after `links.py`. `holdstats.py`, which it calls, adds the numbers each dot opens with (rounds won, kills, survival, guns, grenades), from the same rounds and players. It needs `kits.py` first. `holds.py` also counts how often each numbered position is held, by the same rule (`used`), so both lists show the same kind of share.
   - `roles.py`, then `roles.py --colours`, writes `data/roles/<map>.json`: the player colours, which CT spots are one player's. Run it after `links.py`. Then `awpwho.py` writes `data/awpwho.json`: which colours have the AWP at each CT spot. Run that again whenever `roles.py` has run.
   - By buy: `kits.py <tar>...` reads what every player carried, `contact_prep.py --rest` and `contact.mjs` with `DIR=contact_rest` find the first contacts of the rounds that are not full buys, and `buys.py` counts positions and lineups for full buys, half buys, ecos and pistol rounds (`data/buys.json`; `data/buys/<map>.txt` is a list to read). Spots that only matter on another buy are numbered from 100. `spotsheet.py <repo folder>` makes the sheets to name them from; the names go in `data/names2/<map>.json`. Then `together.py --buys`.
7. `publish.py <site folder>` writes `data.js`. `bybuy.py` adds the numbers for each buy; alone, `bybuy.py <site folder>` brings an existing `data.js` up to date. `awps.py` marks the spots whose clip shows an AWP, with the colours of who has it. It leaves out any lineup without a picture, and marks those that never landed in the game with `unsure`. `results.py <site folder>/spots.js` writes the teleport spots.

A landing counts when it is within 60 units of the pros' for smokes and fire, and 100 for flashes and HE grenades. Throws made late in a jump or while dropping off a ledge are the ones that usually miss.
To check by eye: `look.py <recording>` makes sheets of throws.

Not used any more, kept for reference: `positions.py`, `lineups.py`, `build.py`, `facts.py`, `sheet.py`, `recount.py`, `assemble.py`, `recheck.py`, `runups.py`, `runups2.py`, `airticks.py`, `check_spots.py`, `make_spots.py` and `render/render.mjs`. Most made the first version, which showed where players stood 20 seconds into the round.
Check: `physics.py` compares aim angles with the flight path.

Needs Python with polars, numpy, scipy and pillow; Node with puppeteer-core, three and three-mesh-bvh; ffmpeg 8 for recording; Source 2 Viewer CLI to export maps and radars from a CS2 install.

Position pictures belong to a place, not to a number: `pictures.py` notes where each one was taken (`data/capture/pos_at.json`, `hold_at.json`), and `bybuy.py` gives a spot the picture taken within 100 units of it that looks the same way, under whatever number it was filmed (`pic` in `data.js`). After filming positions, run `python code/pictures.py filmed <map> pos-ct-3 ...`; until then the site says there is no picture.

To recount without disturbing filming, make the new counts in `next/` (a copy of `code/` and `data/`) and put them in place with `swap_counts.sh` once nothing is filming positions. `bybuy.py <folder with data.js>` can publish from `next/` before that. `usecount.py` counts how often each lineup is thrown on the same matches.

To correct a callout, edit `data/names2/<map>.json` (copies are in `names2/` here) and rerun `publish.py`.

`callouts.py <site folder>` writes `callouts.js`, the callout for every bit of floor: what the label under the map says for the spot under the mouse, and the names the Callouts button writes on the map. Takes about half a minute. Run it again after names change; to correct one, edit the lists at its top. `ALSO` holds the second names the label shows beside the first. `--sheets <folder>` draws the result to check.

### Smokes, fires and the dots

- `holdviews.py` works out the view usually held from every dot, and `smokesight.mjs` with `holdsmokes.py` which smokes can really be seen from it. `holdshots.py` films them.
- `always_pick.py` finds the lineups and positions where a smoke or fire is up in more than half of pro rounds at the throw or the landing. `smoke_examples.py` picks real rounds for the positions. With `PROPS=1`, `capture.py`, `capture_pos.py` and `stands.py` film with those up; `props.py` drops them and checks each one landed.
- The smoke stays in even where it hides the aim point or the landing. Only when it is usually there just for the landing is the aim picture a clear one (`aimback.py`).
- `smokes.sh` to `smokes5.sh` are the filming queues, in order; `follow4.sh` to `follow6.sh` cut each film as it finishes. `plainpos.py` uses a take as it is, for a position whose first enemy is still just out of sight.

### Throws from your own spawn, and molotovs that stop smokes

- **Hold W from spawn.** `spawnruns.py` follows each early thrower's real movement and keeps the ones who ran dead straight from their own spawn without turning. `spawnruns_sum.py` groups them by where they land, and `spawnlineups.py` writes each spawn's own version to `next/spawn`. They get `holdw` in `data.js`, and the page names the key (D on Train). `spawnfilm.py` films them from the spawn itself, and corrects the run length from where the grenade really left the hand. A throw from a place anyone in spawn can walk to is not one of these. `spawnface.py` reads which way each spawn faces, for the close-up people tap to pick theirs. A spawn without a throw says so; it never points at another spawn.
- **Molotovs that stop smokes.** A smoke that touches fire goes off on the spot. `smokeblock.py` and `smokeblock2.py` find smokes that went off short of where they were heading, in a fire. `roofire.py` lists fires burning where no player ever is, and `passrate.py` counts how many of the smokes that came past were stopped. Before calling a throw useless because nobody stands where it lands, check these: pros repeat throws for a reason. The ids are in `data/blocks.json`, the sentence on the page in `data/why.json`, and `blockadd.py` joins the rare ones to the lineups.
- Their clips show it happening. `blockfilm.py` and `blockfilm2.py` film the molotov and then a real enemy smoke flying into it, and `blockcut.py` cuts the take. `recut.py` leaves those clips alone.
- `buylineups.py` counts these and the spawn versions from their own throws, because `buys.py` mixes up spots that are close together.

**Doors and glass.** Some throws only land with a door open or a window broken, and the video has to make that obvious.

- `doorfind.py` reads every door and window from the map files and lists the lineups that fly close to one. `doorcheck.py` throws those with the door shut, open, swung each way and gone. With `GLASS=1` it throws twice in a fresh round, first at the whole pane and then through the hole. `doorids.py` lists what has not been checked.
- `doorintro.py` decides what each one needs and films the door opening from the side you throw from. `doorcut.py` puts that in front of the clip with a caption, and keeps a small label on the rest. Run it after `recut.py`. `results.py` picks a take filmed with the door in that same position, so the throw and the landing match the caption. If a recording lost seconds partway, `gapsync.py` shows which stretches still line up with its log.
- `publish.py` writes the same need on the page.

**Fire that is already burning.** `late.py` films smokes that land in a fire: it lights the fire as the smoke comes down, or repeats the throw until it lands right.

**Publishing lineups only.** `keepsides.py` puts new lineups into the live `data.js` and leaves positions, dots and their counts as they are, so two people can publish at once.

## Where the data is kept
Everything the scripts read or produced is in `F:\cs2-data`. Run the scripts from there, because they use relative paths:
- `data/raw`: the raw match archives (about 130 GB). `data/sums_*.txt` has their published checksums.
- `data/clean`: the summary tables. The rest of `data` is what the scripts produced.
- `vrf`: Source 2 Viewer, the ten exported maps (`glb`, about 15 GB) and the radars (`out`).
- `code`, `render`: working copies of the scripts. `requirements.txt` lists the Python packages.

## Data and terms

Match data: weyoung-open-lab/cs2-s-tier-demos on GitHub, 5,477 maps from 65 S-tier events, and 306 more maps from Hugging Face: blanchon/opencs2_dataset_demo, Malekbennabi3/CS2_MAJOR and skkwowee/chimera-cs2. Its terms allow non-commercial research and teaching only, and not profiling or contacting players.
Map pictures, radars and icons come from the local CS2 install and belong to Valve. Keep this site non-commercial.

## Where the pictures and clips live
The lineup pictures and clips (about 600 MB) are too big for Vercel's upload limit, so they sit in the Cloudflare R2 bucket `cs2-media` at `https://cs2-media.chrisj.uk`. The page, data and 3D models stay on Vercel.

1. `~/Desktop/landing/private/venv/Scripts/python.exe code/fingerprint.py mark site` puts the hidden marks in whatever is new (next section). `upload.py` sends nothing without them.
2. `python code/upload.py site <version>` uploads what changed, prints a line for `commitments.txt` and prints the `MEDIA` address. Use a new version name when pictures change: browsers keep the old ones for a year. It needs `wrangler login` first.
3. `MEDIA=<that address> python code/publish.py site` writes a `data.js` that points at them. Without `MEDIA` the page looks for `img/` and `clips/` next to itself, which is handy for a local check.

## Whose they are
Every picture and clip carries two marks nobody can see, by the methods of [landing](https://github.com/chrisJuresh/landing), whose README says what they survive:

- *Pixel Seal*, Meta's open watermark: 256 bits that say whose it is, which anybody can read.
- *The site pattern*: specks only a key can predict, different in every file, so it also tells which one was copied. The key is made from landing's `private/key`.

`fingerprint.py check site <file>...`, with landing's Python, says whether a picture or clip found somewhere is one of these, and which. A screenshot, a crop or a smaller copy will do. A view from inside a smoke has almost nothing in it to hide a mark in, so those read weakly.

Speed comes first, so they add next to nothing to what has to be loaded: on 109 files from every map, pictures came out 0.2% bigger and clips 0.3%. They can't be seen, and nothing is compressed twice. Whatever cuts a picture or clip saves it through `keep.py`, which keeps an uncompressed twin in `site/clean/`. The marks go into the twin, and that is compressed once, with the settings the unmarked one had. (Giving marked files more room, until they measured as close to the original as unmarked ones, made clips 39% bigger for a difference nobody can see.) `site/marked/state.json` has the numbers for every file. `twins.py site` cuts a twin again from its recording if one is missing.

Each line of `commitments.txt` is the hash of a list of the originals' own hashes, kept in `data/commitments`. The day it was committed proves they existed by then.

## Saving maps on a device
"Save offline" at the foot of the page keeps maps on the device, about 1 GB for all ten. `offline.js` fetches them and `sw.js` answers the page from them; in the Android app the app does both (`android/README.md`). Visitors who never ask for it have no service worker.

- Vercel runs `node offline.mjs` on each release. It writes `offline.txt`, a line for every file with its digest, size and map, and `build.txt`, which says which list that is.
- The pictures and clips have a list of their own next to them on Cloudflare, which `upload.py` makes at its end and `offline.mjs` adds. For a version that has none: `python code/medialist.py site <version>`. Without it a release fails and the last one stays up.
- A new file the page itself needs goes into `PAGE` in `offline.mjs`.
- The bucket's CORS rule lets only `https://cs2.chrisj.uk` read the files from a script.

## The "Open in CS2" button
`Start CS2 Guide.cmd` runs `helper/cs2-guide.ps1`, which serves the site at `http://localhost:8377` and passes a lineup to the game. It needs Windows, Steam and CS2, and nothing else installed.

- It answers this PC only, accepts requests only from its own page, and builds every game command itself from checked numbers.
- It starts CS2 with `-insecure`, because CS2 opens its command port only in that mode. That copy can't join VAC servers, so restart CS2 before queueing online.
- CS2 opens that port to the whole network, so the helper sets a new random password every time it starts the game.
- The public site doesn't show the button.
- `spots.js` holds a teleport spot for every lineup that the game accepted. They come from the recordings, so after changing lineups record those again and rerun `results.py`. Without this, about a third of the spots put you inside a wall.

## The 3D maps

- `maquette/` cuts the roofs off each map and packs it as a small model in `models/<map>.js`. What was cut off goes into `models/<map>-light.js`: it is never drawn, but it casts shade and says which spots are indoors. Its README has the steps and the known flaws.
- `players/` poses the game's default CT and T and lists every spawn point, for `models/players.js`. Its README says where the spawns come from.
- `scene/` is the 3D engine. `npm install`, then `node build.mjs` writes `scene.js` at the root.
- `scene/drawings.mjs` makes the line drawings in `assets/outlines` that show while a model loads, from the side and from above, as the map opens and turned to either side. Browsers ask for a newer one every time (`vercel.json`): an old drawing would not fit the new map. Run it again, for all maps or only those you name, after the shape of a model or the opening view changes; the light does not matter. With `SOFT=1` it works without a graphics card, a few minutes slower. It needs puppeteer-core and Chrome; point `PUPPETEER` at the `package.json` of a folder that has it.

Marker heights come from the data, not the model: on Nuke some throws stand on roofs the model leaves out.
