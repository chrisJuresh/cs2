// Adds the pictures of bounced light and lamps to models/<map>-light.js.
import fs from 'fs'; import sharp from 'sharp';
const [,, mf, file] = process.argv, man = JSON.parse(fs.readFileSync(mf)), text = fs.readFileSync(file, 'utf8'), at = text.indexOf(']=') + 2, out = JSON.parse(text.slice(at, text.lastIndexOf('}') + 1)), before = text.length;
out.bounce = {range: man.range, levels: {}};
for (const lv in man.levels) { const o = out.bounce.levels[lv] = {floor: man.levels[lv].floor}; for (const k of ['up', 'side']) { o[k] = 'data:image/webp;base64,' + (await sharp(man.levels[lv][k]).webp({quality: 84, effort: 6, smartSubsample: true}).toBuffer()).toString('base64'); console.log('   ', lv, k, 'KB', Math.round(o[k].length / 1024)); } }
fs.writeFileSync(file, text.slice(0, at) + JSON.stringify(out) + ';\n'); console.log('   ', man.map, 'light KB', Math.round(fs.statSync(file).size / 1024));
