// How far below each molotov's burst the ground is, and its height. Usage (from F:/cs2-data/render): node drop.mjs <map>  ->  check/drop_<map>.json
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));const t='_dr_'+process.argv[2]+'.mjs';
fs.writeFileSync(t,s+`
const S=JSON.parse(fs.readFileSync(ROOT+(process.env.SITE3||'data/site3.json')))['de_'+m],out={};
const down=(x,y,z)=>{if(!clear(x,y,z,x,y,z-3000)){let a=0,b=3000;while(b-a>1){const c=(a+b)/2;clear(x,y,z,x,y,z-c)?a=c:b=c}return Math.round(a)}return 9999};
for(const l of S.lineups)if(l.type==='molotov'){const [x,y,z]=l.land;out[l.id]=[down(x,y,z+2),...[[12,0],[-12,0],[0,12],[0,-12]].map(d=>clear(x,y,z+2,x+d[0],y+d[1],z+2)?down(x+d[0],y+d[1],z+2):null)]}
fs.writeFileSync(ROOT+(process.env.OUT||'check')+'/drop_'+m+'.json',JSON.stringify(out));`);
await import('./'+t);fs.unlinkSync(t);
