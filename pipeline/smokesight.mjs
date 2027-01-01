// Which smokes can really be seen from each dot: lines from the eyes to points all over the smoke, against the walls of the map. Usage (from F:/cs2-data/render): node smokesight.mjs <map>   adds `seen` (0 to 1) to data/holdviews/de_<map>_raw.json
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));
fs.writeFileSync(`_ss_${process.argv[2]}.mjs`,s+`
const F=ROOT+'data/holdviews/de_'+m+'_raw.json',D=JSON.parse(fs.readFileSync(F));let n=0;
for(const h of Object.values(D))for(const v of h.views){const [X,Y,Z]=v.me;for(const s of v.smokes){const [x,y,z]=s.at,a=Math.atan2(y-Y,x-X)+Math.PI/2;let k=0,t=0;for(const u of[-110,-55,0,55,110])for(const e of[15,60,105]){t++;if(clear(X,Y,Z+62,x+Math.cos(a)*u,y+Math.sin(a)*u,z+e))k++}s.seen=+(k/t).toFixed(2);n++}}
fs.writeFileSync(F,JSON.stringify(D));console.log(m,'smokes looked at',n);process.exit(0);`);
await import(`./_ss_${process.argv[2]}.mjs`);
