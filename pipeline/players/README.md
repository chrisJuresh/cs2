# The players on the spawn points

`models/players.js` holds one CT (SAS with an M4A4) and one T (Phoenix with an AK-47), plus where they stand on all ten maps. `../scene/src/players.js` draws them.

    F:/cs2-data/maquette/venv/Scripts/python.exe players.py     # poses them, makes the textures, lists the spawns -> F:/cs2-data/players
    node players.mjs                                            # fewer triangles, packed -> models/players.js

The second step uses the packages in `../maquette`, so run `npm ci` there first. Run both again when Valve moves a spawn, then `../scene/stills.mjs` four times.

## Light

They use the floor's own paint and light, so sun, shade, lamps and the theme reach them like any crate, and they cast shadows in the sun. Two things are worked out from the posed body by `shade()` in `players.py`:

- how open each bit of the body is, which darkens folds, the inside of the legs and under the arms;
- how much light the body keeps off the ground around it, a small picture laid on the floor under each player. Without it they seem to float wherever the sun does not reach.

Their colours are lifted a little more than the map's (`LIFT` in `../scene/src/players.js`), the dark CT kit most. Lift them much further and they look pasted on.

## Which spawns

The order asked for was FACEIT, then Valve's Premier, then Valve's Competitive.

- **FACEIT:** none found (searched January 2027). There was no published list of its spawns and no FACEIT demo to measure. None of the 4,449 recorded matches names FACEIT as its server. So whether FACEIT moves any spawn is not known here.
- **Premier and Competitive:** both use the same map files and the same points, so these are what the site shows. They are the `info_player_counterterrorist` and `info_player_terrorist` entities that are enabled and have priority 0. Higher priorities only fill up when a side has more than five players, and the disabled ones are for 2v2.

Checked against the professional matches, which also play on these files: all of about 141,000 player positions at the end of freeze time are exactly on a spawn point in the game's files. All but 128 are on the points used here. Those 128 are on Cache before the update of 9 September 2026 that added spawns there; the 9,840 on Cache since then all match. Every one of the 140 points was used in a real match.

| Map | CT | T |
| --- | --- | --- |
| Ancient | 5 | 5 |
| Anubis | 5 | 11 |
| Cache | 5 | 10 |
| Dust II | 5 | 15 |
| Inferno | 6 | 5 |
| Mirage | 5 | 10 |
| Nuke | 5 | 8 |
| Overpass | 5 | 11 |
| Train | 8 | 6 |
| Vertigo | 5 | 5 |

Heights come from the matches, because the points in the map files float a little above the ground.
