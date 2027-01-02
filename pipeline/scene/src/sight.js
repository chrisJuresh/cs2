// Is there a map to see? Looks at the page's own canvas, so it finds out about anything that goes wrong on the way to the screen, whatever the reason.
// on(x, y): whether the map is at that pixel of the page. Call it in the same task as the drawing: a canvas is empty afterwards.
// Some browsers hand out a made-up picture here, against tracking, so two known greys go along; if those come back wrong, nobody can say.
// mid: how bright the map is, 0 to 255. spread: how much that differs from spot to spot; next to nothing where a map is missing or has one flat colour. Null when too little of the map is in view to say.
// all: with nothing at all to go by, take the whole picture. The graphics card also says where the map is, and one that draws nothing says it is nowhere.
export function sight(canvas, W, H, on, all = false) {
  const w = 96, h = Math.max(1, Math.round(w * H / W)), c = document.createElement('canvas'); c.width = w; c.height = h + 2; const g = c.getContext('2d', { willReadFrequently: true }); if (!g) return null;
  let at = []; const every = []; for (let y = 3; y < h; y += 4) for (let x = 3; x < w; x += 4) { const i = (y * w + x) * 4; every.push(i); if (on((x + .5) / w * W, (y + .5) / h * H)) at.push(i); } const any = !at.length && all; if (any) at = every; if (at.length < 24) return null;
  g.fillStyle = '#282828'; g.fillRect(0, h, w, 2); g.fillStyle = '#c8c8c8'; g.fillRect(w / 2, h, w, 2); g.drawImage(canvas, 0, 0, w, h); const d = g.getImageData(0, 0, w, h + 2).data;
  for (let x = 2; x < w; x += 7) { const v = d[((h + 1) * w + x) * 4 + 1]; if (Math.abs(x - w / 2) > 2 && Math.abs(v - (x < w / 2 ? 40 : 200)) > 12) return null; }
  const l = at.map(i => (d[i] * .2126 + d[i + 1] * .7152 + d[i + 2] * .0722) * d[i + 3] / 255).sort((a, b) => a - b), mean = l.reduce((a, b) => a + b) / l.length;
  return { any, n: l.length, mid: l[l.length >> 1], spread: Math.sqrt(l.reduce((a, b) => a + (b - mean) ** 2, 0) / l.length) };
}
