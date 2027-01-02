# Scene

The 3D map behind the page. `src/` is bundled with three.js into one classic script, `scene.js`, that defines `window.Maquette`.

    npm install
    npm run build                    # writes ../../scene.js  (add --sizes after `node build.mjs ../../scene.js` to see what takes space)
    node build.mjs test/scene.js     # writes a private build for test/test.html
    npm run standin                  # rough stand-in models in F:/cs2-data/maquette/standin

`node test/shots.mjs <prefix> "open <query> 1440x900[@2]" "js;;name" ...` runs a list of steps in headless Chrome and saves each picture to F:/cs2-data/maquette/scene-review.

`node test/flicker.mjs [map ...]` (after `node build.mjs test/scene.js`) looks for surfaces that flicker while a map moves and saves the worst views, with the flickering parts marked, to the same folder.

| File | What it does |
| --- | --- |
| `index.js` | The public API, map changes, selection, the frame loop |
| `sight.js` | Whether there is a map to see in the finished picture |
| `studio.js` | Theme, key light and shadow map, ground, the frame pipeline |
| `panes.js` | The same map several times on one canvas, each with its own sun (`lighting.html`) |
| `model.js`, `glb.js` | Reads a map model, learns floor heights and outline, sets up its materials |
| `camera.js` | Camera poses, framing inside the free area, mouse, wheel and key input |
| `touch.js` | Fingers and pens: move, pinch, twist, tilt, glide, double tap |
| `players.js` | The CT and T on every spawn point, lit like the floor they stand on; hidden in first person |
| `throws.js` | Arcs, marks, footprint, smoke, fire and bursts |
| `markers.js` | The DOM buttons and how they avoid each other |
| `names.js` | The callouts written on the map, when they are switched on |
| `light.js` | For touch screens and slow computers: works the light of a map out once, on the device, and keeps it in a picture |
| `volumes.js` | For the same devices: smoke and fire worked out once in 3D textures |
| `shaders.js` | All GLSL, except the water, smoke and fire volumes |
| `water.js` | The water and waterfalls: ripples, sky and sun on the baked bed, streaks that run down |
| `moving.js` | Rain, drips, steam, mist and dust, drawn in one go from the places `moves.py` found in the map |
| `spread.js` | A light that runs over the floor, when the page around the map sends one: corners, triangles and when it reaches each corner |

The model is cut open, but the light is the real map's. `models/<map>-light.js` (made by `../maquette/light.py`) holds the walls, roofs and ceilings that were cut off, and a picture of how much sky each spot sees. There are two shadow maps, side by side in one texture so that each pixel reads only one: the model as it stands shades the cut tops and the studio floor, and the model plus its missing parts shades everything inside. Under a roof the sky gives way to the light worked out in advance by `../maquette/bounce.py` (daylight through doors, windows and skylights, sun off walls and floors, and lamps), or to the plain `room` colour where a file has none. `lamp` in the theme sets how strong the lamps are; their shining parts and halos come from `../maquette/glow.py`. Without that file a map is lit as it stands.

How a frame works: nothing is drawn unless something changes. While things move, one frame is drawn at a time. When everything rests, 20 more frames with tiny offsets are averaged, which smooths edges and soft shadows, and then drawing stops. Slow machines draw moving frames at a lower resolution.

### The fast path

Drawn as above, every pixel of every frame takes about sixty texture reads, most of them for soft shadows. A tablet can't do that. Nothing about the light depends on where you look from, so with `fast` (the default where the main pointer is a finger, and for three days on anything that proved too slow for live light) it is stored. Strong phones (`STRONG` in `index.js`) are left out: they draw like a computer, so the sun and the shadows move from one side to the other.

- `models/<map>-unfold.js`, made by `../maquette/unfold.py`, lays every surface of a map out flat in one square, the atlas.
- `light.js` draws the map into that atlas with the same shader the computer uses (`MODEL_FS` with `STORE`), so both look alike. It does so in small pieces between frames, and waits while you touch or scroll. First a quick version (1 sample), then at rest a fine one (8). Two atlases are kept, so going back to the other side is instant, and the quick version of the other side is made ahead (`ahead`, `expect`), before the fine one of this side. While a map is set up the pieces are large, because one small piece per picture leaves the graphics card idle: on a Galaxy Tab S6 Lite that took 2.4 s instead of 1.4. One is about 85 MB of graphics memory; a very slow graphics card gets half the width and height.
- Then the map (`DRAW_FS`) reads its colour and its light, and nothing else. Every shader does the last colour step itself (`finish`) and draws straight to the page; at rest 8 frames are averaged.
- The shadow of a landed smoke has a small shadow map of its own (`Light.cast`).
- Water, leaves, falling water, rain and steam keep moving at rest, as on a computer, but only they are drawn, over a copy of the finished picture (`movingFast`). They hold still while you scroll the page, and stop for good on a tablet that can't keep up. Leaves take the light of the spot where they hang at rest.

A change to the light in `MODEL_FS` shows up in both. A change to what is drawn on top needs a look at both: `create({fast: true})` and `create({fast: false})`. After a new model, run `../maquette/unfold.py` again.

What a Galaxy Tab S6 Lite taught about staying smooth, measured on the tablet itself:

- The first use of a shader stops the page for 20 to 60 ms, so `warm` and `ready` in `index.js` get all of them (and the map's pictures) done before the map shows. A new kind of thing in the scene belongs there too; `tests/flows-touch.spec.js` fails if a shader is made later.
- The size of the canvas costs more than what is drawn into it. When frames come late `paceFast` makes the canvas itself smaller while the map moves, and remembers it for that size of map. At rest it is always full size.
- While the page scrolls (`stored.paged`) the map does nothing, and it only gets a new name afterwards.
- `--bg` and the other colours reach every element. Animating them restyles the whole page in every frame, so touch screens blend with a view transition instead (`setLook` in `app.js`). The map is left out of it (`data-blend` in `style.css`), or its old picture would fade away beside the map that turns.


A value used in both halves of a shader needs the same precision in both (`uniform highp`, where the fragment half starts with `precision mediump float`). Graphics cards in computers let a difference pass, a Mali chip refuses the shader and the map is missing. `tests/strict.js` checks it. A device that refuses a shader anyway gets the live light for a day (for ten minutes when it gives no reason, and not at all while the page is hidden: a tablet with its screen off may get no graphics card), and `?speed` shows why. So does one that stores no light at all (`black` in `light.js`): on an Adreno 750 a driver bug once turned `c *= 1. + uRim * rim` into 0 and every map black, while the same sum in another order was right.

Whatever goes wrong, there is a map in the end. Stored light and live light each make room for the other, and after both comes the flat map in `app.js` (`goFlat`), which needs no graphics card. `sight.js` looks at the finished picture of each map in each light, so it also catches faults nobody has met yet, a map that is missing but for its shadow among them. A way counts as failed when it refuses a shader, comes out black or empty, throws while drawing, gets no further for half a minute while a map is made ready, or loses the graphics card for 6 seconds or three times in a minute. The first three are remembered for a day (`stored-light-refused`, `live-light-refused`, `3d-failed` in the browser's storage); the flat map has a button to try the 3D again. `tests/maps.spec.js` breaks each of them on purpose.

`?speed` in the address of the page shows the frame rate on any device. `node test/bench.mjs mirage/t [--gpu] [--cpu=6] [--scene=file]` measures turning, zooming and resting at the size of a Galaxy Tab S6 Lite, by default on the processor alone, which is slower than any tablet but shows what each change saves.

`build.mjs` leaves out parts of three.js that a scene with only custom shaders never reaches (standard material shaders, XR, environment maps). If a built-in three.js material is ever added, remove those stubs.

## API

As in the contract, plus:

- `create({theme, models, standCentre, fast})` and `setTheme(theme, ms)`, which moves the light there over `ms`; when the new sun is on the other side of the map it crosses the sky. Theme: `ground, line, shadow, shadowOpacity, exposure, key, fill`, and optionally `room` (the light under a roof), `rim, wall, deck` (plaster colours) `pool` (strength of the light on the floor) and `power` (strength of the sun against the sky). For a low sun: `sun` (`[direction, height]` in degrees, 0 is south, 90 east, 180 north), `glow` (light from the bright horizon around it), `far` (colour of the floor away from it), and for first person `top`, `air` and `airSun` (the sky overhead, at the horizon, and toward the sun). The four looks of the page are `THEMES` in `looks.js`; `DAY` there puts the sun over each map, and `lookFor` joins the two. Going from one side to the other, the sun passes through noon.
- `loadMap(id, {theme})` takes a function that gives the theme of the new map, asked for once the old map is dark.
- `setFacing(degrees, ms)` turns the map in quarters until that side is nearest to the bottom, `null` turns it back. Every map opens at its own angle, `OWN` in `index.js`. After changing one, run `drawings.mjs`.
- `create({panes: [element, …]})` shows the map once in each element, which must lie over the canvas, with one camera for all. It always uses the live light, and `models/<map>-suns.js` for shade from any direction. `light(i, theme)` lights one of them, `light(i, a, b, k)` with a moment between two themes. A `view` event tells the camera's `{az, el}`. The light that reaches rooms after a bounce is still worked out for the two suns in `bounce.py`, mixed by how far east or west the sun stands.
- `standCentre: 'free'` puts the first-person view in the middle of the free area; by default it is the middle of the canvas.
- `name` and `ground` in `loadMap` are accepted and ignored.
- A marker with `minor: true` is a dot from the start; its name shows on hover or focus.
- `state` events also carry `level`.
- `setLevel('upper')` shows the whole building, the lower storey in its true place under the upper one. `setLevel('lower')` lifts the upper storey off. The skirt of the upper storey is stretched down to the ground so it never floats; both views share the same ground.
- `covered(x, y, z)` (game units) is true when a point of the lower storey is hidden under the upper one. It reads a height grid made at load. False on maps with one storey and until the model has loaded.
- `setNames([{name, x, y, z}])` writes callouts on the map (game units), the most important first: one that would overlap a marker or an earlier name is left out until there is room.
- `at(x, y)` is the point of the map, in game units, that shows at a pixel of the canvas: the first surface there. Null beside the map, in first person and until the model has loaded. `on('view', f)` tells when to ask again, as the map moves under a mouse that rests.
- A selected landing that walls or the upper storey would hide is drawn through them, and the hidden part of its arc is dashed.
- With a mouse, dragging turns the map. With fingers it works like a map app: one finger moves it, two pinch, twist and tilt (side by side, up or down), a double tap zooms in, a double tap held and slid zooms with one hand, a two-finger tap zooms out. The spot under the finger stays there. Labels let drags through. The top view never turns, so north stays up.
- `Maquette.attachTouch(element, labels, cam, calm)` is the same gestures for something else; the page uses it for the flat radar.
- In the top view, dragging pans. In first person, zoom narrows the view and `reset()` looks back at the aim point.
- A label that has no room gets the class `mini` (a dot). `dim`, `active` and `has-yaw` are set too. `--yaw` is the facing on screen in degrees, clockwise, 0 pointing right. `--wedge` colours the wedge.
- A small place with `kinds: [[type, count], …]` shows a tiny shape for each type (`.mk-one`, the same shapes as the landing marks), centred on its exact spot. Where places crowd together, the ones later in the list wait until you zoom in.
- Labels contain `.mk-label` and `.mk-n`; positions show only the number and carry the name in `title` and `aria-label`.
