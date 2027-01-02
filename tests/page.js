import { test as base, expect } from '@playwright/test';
export { expect };
export const MAPS = ['mirage', 'dust2', 'inferno', 'nuke', 'ancient', 'anubis', 'cache', 'overpass', 'train', 'vertigo'];
// every test fails if the page throws or asks for a file that isn't there
export const test = base.extend({
  problems: [async ({ page }, use) => {
    const found = [];
    page.on('pageerror', e => found.push('error: ' + e.message));
    page.on('response', r => { if (r.status() >= 400) found.push(`${r.status()} ${r.url()}`); });
    await use(found); expect(found, 'errors and missing files').toEqual([]);
  }, {auto:true}],
});
export const settled = page => expect(page.locator('#wait')).toHaveText('', {timeout:60_000});
export async function open(page, hash = 'mirage/t') { await page.goto('/#' + hash); await expect(page.locator('html')).toHaveClass(/ready/); await settled(page); }
export async function to(page, hash) { await page.evaluate(h => { location.hash = h; }, hash); await settled(page); }
export const state = page => page.evaluate(() => { const a = document.activeElement, r = a.getBoundingClientRect(); return {hash:location.hash, q:st.q, focus:a.dataset.l || a.dataset.place || a.dataset.p || a.tagName, inView:r.top >= 0 && r.bottom <= innerHeight, h1:document.querySelector('h1')?.innerText}; });
// The map stands still, so what is measured now is still there for a tap. Not only a fixed wait: without a graphics card a single frame can take over a second, and a change is done only after a few of them.
// The flat map moves in ways this doesn't see; there the wait alone has to do
export const standstill = async (page, least) => { let was; await page.waitForTimeout(least); await expect.poll(async () => { const before = was; was = await page.evaluate(async () => { for (let i = 0; i < 4; i++) await new Promise(r => requestAnimationFrame(r)); return [scrollY, !flat && scene._.tw.m.size, ...[...document.querySelectorAll('.mk')].map(e => e.style.visibility + e.parentElement.style.transform)].join(); }); return was === before; }, {message:'the map stands still', timeout:60_000}).toBe(true); };
// a point of the map, 3D or flat, with no name, number or throw near it
export const bare = page => page.evaluate(() => {
  const c = document.querySelector(flat ? '#flat' : '#scene'), r = c.getBoundingClientRect(), near = [...document.querySelectorAll('.mk, #flat .pin, #flat .nade')].filter(e => e.style.visibility !== 'hidden').map(e => e.getBoundingClientRect());
  for (let y = r.top + 40; y < Math.min(r.bottom, innerHeight) - 90; y += 8) for (let x = r.left + 30; x < r.right - 30; x += 8) { const e = document.elementFromPoint(x, y); if (e && c.contains(e) && near.every(b => Math.hypot(Math.max(b.left - x, 0, x - b.right), Math.max(b.top - y, 0, y - b.bottom)) > 30) && (flat || scene._.beside([x - r.left, y - r.top]) > 30)) return [x, y]; }
});
// the flat radar instead of the 3D, for tests that are about the rest of the page
export const flatOnly = page => page.route('**/scene.js', r => r.fulfill({contentType:'text/javascript', body:''}));
