import {boot,save} from './lib.mjs';import fs from 'fs';const m=process.argv[2];const site=JSON.parse(fs.readFileSync('../data/site.json'));const M=site.maps['de_'+m];
const out=`C:/Users/Chris/Desktop/cs2/img/${m}`;fs.mkdirSync(out,{recursive:true});const {p,close}=await boot();
await p.evaluate(m=>window.load(`/glb/${m}/maps/de_${m}/world.glb`),m);const COL={ct:0x5b9bd5,t:0xe9b44c};let n=0;const t0=Date.now();
for(const l of M.lineups){const s=(l.runup&&Math.hypot(l.runup[0]-l.stand[0],l.runup[1]-l.stand[1])<260)?l.runup:l.stand;const e=l.crouch?46:64;
 const r=await p.evaluate((x,y,z,e,a,b,c,k)=>[shot(x,y,z+e,a,b,73.74,1280,720,.78),shot(x,y,z+e,a,b,24,640,640,.8),third(x,y,z,b,c,k,960,540,.76)],s[0],s[1],s[2],e,l.pitch,l.yaw,l.crouch,COL[l.side]);
 save(r[0],`${out}/${l.id}-aim.webp`);save(r[1],`${out}/${l.id}-zoom.webp`);save(r[2],`${out}/${l.id}-stand.webp`);n++}
for(const side of ['ct','t'])for(const q of M.sides[side].pos){const yw=q.yaw??0;const r=await p.evaluate((x,y,z,b,k)=>[shot(x,y,z+64,0,b,73.74,1280,720,.78),third(x,y,z,b,false,k,960,540,.76)],q.x,q.y,q.z,yw,COL[side]);save(r[0],`${out}/pos-${side}-${q.c}-view.webp`);save(r[1],`${out}/pos-${side}-${q.c}-stand.webp`)}
console.log(m,'zero-tint pieces',await p.evaluate(()=>window.zeroTint||0),n,'lineups',((Date.now()-t0)/1000).toFixed(0)+'s');await close();
