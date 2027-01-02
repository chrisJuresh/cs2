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
| `studio.js` | Theme, key light and shadow map, ground, the frame pipeline |
| `model.js`, `glb.js` | Reads a map model, learns floor heights and outline, sets up its materials |
| `camera.js` | Camera poses, framing inside the free area, mouse, wheel and key input |
| `touch.js` | Fingers and pens: move, pinch, twist, tilt, glide, double tap |
| `players.js` | The CT and T on every spawn point, lit like the floor they stand on; hidden in first person |
| `throws.js` | Arcs, marks, footprint, smoke, fire and bursts |
| `markers.js` | The DOM buttons and how they avoid each other |
| `shaders.js` | All GLSL, except the water |
| `water.js` | The water and waterfalls: ripples, sky and sun on the baked bed, streaks that run down |
| `moving.js` | Rain, drips, steam, mist and dust, drawn in one go from the places `moves.py` found in the map |

The model is cut open, but the light is the real map's. `models/<map>-light.js` (made by `../maquette/light.py`) holds the walls, roofs and ceilings that were cut off, and a picture of how much sky each spot sees. There are two shadow maps, side by side in one texture so that each pixel reads only one: the model as it stands shades the cut tops and the studio floor, and the model plus its missing parts shades everything inside. Under a roof the sky gives way to the light worked out in advance by `../maquette/bounce.py` (daylight through doors, windows and skylights, sun off walls and floors, and lamps), or to the plain `room` colour where a file has none. `lamp` in the theme sets how strong the lamps are; their shining parts and halos come from `../maquette/glow.py`. Without that file a map is lit as it stands.

How a frame works: nothing is drawn unless something changes. While things move, one frame is drawn at a time. When everything rests, 20 more frames with tiny offsets are averaged, which smooths edges and soft shadows, and then drawing stops. Slow machines draw moving frames at a lower resolution.

`build.mjs` leaves out parts of three.js that a scene with only custom shaders never reaches (standard material shaders, XR, environment maps). If a built-in three.js material is ever added, remove those stubs.

## API

As in the contract, plus:

- `create({theme, models, standCentre})` and `setTheme(theme, ms)`, which moves the light there over `ms`; when the new sun is on the other side of the map it crosses the sky. Theme: `ground, line, shadow, shadowOpacity, exposure, key, fill`, and optionally `room` (the light under a roof), `rim, wall, deck` (plaster colours) `pool` (strength of the light on the floor) and `power` (strength of the sun against the sky). For a low sun: `sun` (`[direction, height]` in degrees, 0 is south, 90 east, 180 north), `glow` (light from the bright horizon around it), `far` (colour of the floor away from it), and for first person `top`, `air` and `airSun` (the sky overhead, at the horizon, and toward the sun). The four looks of the page are `THEMES` in `app.js`.
- `standCentre: 'free'` puts the first-person view in the middle of the free area; by default it is the middle of the canvas.
- `name` and `ground` in `loadMap` are accepted and ignored.
- A marker with `minor: true` is a dot from the start; its name shows on hover or focus.
- `state` events also carry `level`.
- `setLevel('upper')` shows the whole building, the lower storey in its true place under the upper one. `setLevel('lower')` lifts the upper storey off. The skirt of the upper storey is stretched down to the ground so it never floats; both views share the same ground.
- `covered(x, y, z)` (game units) is true when a point of the lower storey is hidden under the upper one. It reads a height grid made at load. False on maps with one storey and until the model has loaded.
- A selected landing that walls or the upper storey would hide is drawn through them, and the hidden part of its arc is dashed.
- With a mouse, dragging turns the map. With fingers it works like a map app: one finger moves it, two pinch, twist and tilt (side by side, up or down), a double tap zooms in, a double tap held and slid zooms with one hand, a two-finger tap zooms out. The spot under the finger stays there. Labels let drags through. The top view never turns, so north stays up.
- `Maquette.attachTouch(element, labels, cam, calm)` is the same gestures for something else; the page uses it for the flat radar.
- In the top view, dragging pans. In first person, zoom narrows the view and `reset()` looks back at the aim point.
- A label that has no room gets the class `mini` (a dot). `dim`, `active` and `has-yaw` are set too. `--yaw` is the facing on screen in degrees, clockwise, 0 pointing right. `--wedge` colours the wedge.
- A small place with `kinds: [[type, count], …]` shows a tiny shape for each type (`.mk-one`, the same shapes as the landing marks), centred on its exact spot. Where places crowd together, the ones later in the list wait until you zoom in.
- Labels contain `.mk-label` and `.mk-n`; positions show only the number and carry the name in `title` and `aria-label`.
