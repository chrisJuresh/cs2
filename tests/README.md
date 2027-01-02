# Tests

GitHub runs these on every pull request and every push to `main` (`.github/workflows/ci.yml`). Vercel publishes `main` by itself; after a push, the **Live site** job waits until the published files match and opens the site.

| File | What it checks |
|---|---|
| `files.test.mjs` | Every file the page needs is there, and the lineup data is sound. No browser needed |
| `sweep.spec.js` | Opens every place, position and lineup on every map at 1440 and 360 px: no errors, missing pictures or overflow |
| `maps.spec.js` | All ten models load and are really drawn, and their line drawings stand in the right place until then |
| `flows.spec.js` | Back, pressing the bare map to step out, the faint spots, search, floors, focus and bad links, in Chrome, Firefox, Safari's engine and two phone sizes |
| `flows-touch.spec.js` | Fingers on the map: move, pinch, twist, tilt, glide, taps, and drags that start on a name |
| `look.spec.js` | Contrast in all four looks (CT and T, dark and light), the side setting the light, control names, widths from 320 to 1920 px, opening from disk |
| `lighting.spec.js` | The page to try out the sun, `lighting.html`: three maps in their own light, which side follows which, dragging a sun, the way from T to CT |
| `live.spec.js` | A short check that also runs against the live site |

The workflow also rebuilds `scene.js` and fails if it doesn't match `pipeline/scene/src`.

To run them here:

```
cd tests
npm ci
npx playwright install chromium
npm run files
npx playwright test --project=chromium
```

`SOFT=1` draws the 3D without the graphics card, as on GitHub. `LIVE=https://…` runs the short check against a published copy.
