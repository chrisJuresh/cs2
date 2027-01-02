// Better viewpoints for landings whose first camera was blocked, too far off or inside the smoke: only keeps spots that see most of the smoke or fire, from outside it. Usage (from F:/cs2-data/render): node camfix.mjs <map> <id,...>  ->  data/capture/<map>_camfix.json, three directions each
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));const t='_cf_'+process.argv[2]+'.mjs';
fs.writeFileSync(t,s+`
const S=JSON.parse(fs.readFileSync(ROOT+'data/site3.json'))['de_'+m],out={},DR=JSON.parse(fs.readFileSync(ROOT+'check/drop_'+m+'.json')),want=process.argv[3].split(',');
const free=(x,y,z)=>[[24,0,0],[-24,0,0],[0,24,0],[0,-24,0],[0,0,14],[0,0,-14]].every(d=>clear(x,y,z,x+d[0],y+d[1],z+d[2]));
for(const l of S.lineups){if(!want.includes(l.id))continue;const X=l.land[0],Y=l.land[1],smoke=l.type==='smoke',low=l.type==='molotov'?(DR[l.id]||[0])[0]:0,Z=l.land[2]-(low<240?low:0),tz=Z+(smoke?60:20),L=[];
 const P=(smoke?[[0,0,15],[0,0,60],[0,0,110],[70,0,60],[-70,0,60],[0,70,60],[0,-70,60]]:[[0,0,8],[0,0,40],[40,0,10],[-40,0,10],[0,40,10],[0,-40,10]]).filter(p=>clear(X,Y,Z+12,X+p[0],Y+p[1],Z+p[2]));
 for(let k=0;k<36;k++)for(const el of [2,8,16,26,38,52,68])for(const d of smoke?[620,520,440,370,310]:[420,340,270,210]){const a=k*Math.PI/18,e=el*Math.PI/180,x=X+Math.cos(a)*Math.cos(e)*d,y=Y+Math.sin(a)*Math.cos(e)*d,z=tz+Math.sin(e)*d;
  if(!free(x,y,z))continue;const n=P.filter(p=>clear(x,y,z,X+p[0],Y+p[1],Z+p[2])).length/P.length;if(n<.5)continue;L.push({sc:n*10-Math.abs(el-26)*.05-Math.abs(d-(smoke?470:330))*.006,n,k,el,d,x,y,z})}
 L.sort((a,b)=>b.sc-a.sc);const pick=[];for(const c of L)if(pick.length<3&&pick.every(p=>Math.min((36+p.k-c.k)%36,(36+c.k-p.k)%36)>=5))pick.push(c);
 out[l.id]=pick.map(b=>{const dx=X-b.x,dy=Y-b.y,dz=tz-b.z;return[+b.x.toFixed(1),+b.y.toFixed(1),+b.z.toFixed(1),+(-Math.atan2(dz,Math.hypot(dx,dy))*180/Math.PI).toFixed(2),+(Math.atan2(dy,dx)*180/Math.PI).toFixed(2)]});
 console.log(l.id,L.length,'views',pick.map(p=>'sees '+Math.round(p.n*100)+'% from '+p.d+' up '+p.el).join('; '))}
fs.writeFileSync(ROOT+'data/capture/'+m+'_camfix.json',JSON.stringify(out));`);
await import('./'+t);fs.unlinkSync(t);
