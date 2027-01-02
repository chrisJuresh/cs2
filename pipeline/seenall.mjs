// Which usual smokes and fires can really be seen past the walls, from every position, lineup and landing camera. Usage (from F:/cs2-data/render): node seenall.mjs <map>   adds `seen` (0 to 1) to data/always/<map>_raw.json, or to the file given after the map
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));
fs.writeFileSync(`_sa_${process.argv[2]}.mjs`,s+`
const F=ROOT+(process.argv[3]||'data/always/'+m+'_raw.json'),D=JSON.parse(fs.readFileSync(F));let n=0;
for(const h of Object.values(D))for(const v of Object.values(h)){const [X,Y,Z]=v.me;for(const s of v.smokes){const [x,y,z]=s.at,a=Math.atan2(y-Y,x-X)+Math.PI/2,fire=s.kind==='molotov';let k=0,t=0;for(const u of fire?[-90,-45,0,45,90]:[-110,-55,0,55,110])for(const e of fire?[8,25,45]:[15,60,105]){t++;if(clear(X,Y,Z+62,x+Math.cos(a)*u,y+Math.sin(a)*u,z+e))k++}s.seen=+(k/t).toFixed(2);n++}}
fs.writeFileSync(F,JSON.stringify(D));console.log(m,'looked at',n);process.exit(0);`);
await import(`./_sa_${process.argv[2]}.mjs`);
