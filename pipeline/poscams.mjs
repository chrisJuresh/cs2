// A clear third-person view of every position, from behind the player so you also see what they face. Usage (from F:/cs2-data/render): node poscams.mjs <map>   adds the spots numbered from 100 to  data/capture/<map>_standcams.json;  <map> peek does the usual peeks (peeks.py), into <map>_peekcams.json
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));
fs.writeFileSync(`_pc_${process.argv[3]||''}${process.argv[2]}.mjs`,s+`
const S=JSON.parse(fs.readFileSync(ROOT+(process.argv[3]==='smoke'?'data/capture/paths_smoke.json':process.argv[3]==='peek'?'data/capture/paths_peek.json':process.argv[3]==='new'?'next/paths_new.json':'data/capture/paths.json'))),F=ROOT+'data/capture/'+m+(process.argv[3]==='peek'?'_peekcams.json':'_standcams.json'),out=process.argv[3]==='peek'?{}:JSON.parse(fs.readFileSync(F));let bad=0;
const free=(x,y,z)=>[[14,0,0],[-14,0,0],[0,14,0],[0,-14,0],[0,0,14],[0,0,-14]].every(d=>clear(x,y,z,x+d[0],y+d[1],z+d[2]));
for(const [key,v] of Object.entries(S)){const [mm,id]=key.split('|');if(mm!==m||(process.argv[3]?.startsWith('pos-')?id.split('@')[0]!==process.argv[3]||!id.includes('@'):!['smoke','new','peek'].includes(process.argv[3])&&+id.split('@')[0].split('-')[2]<100))continue;const [X,Y,Z,,yaw]=v.me[v.contact],b0=(yaw+180)*Math.PI/180;let best=null;
 for(let k=-9;k<=9;k++)for(const el of [10,18,28,42,60])for(const d of [260,220,180,140,105,80]){const a=b0+k*Math.PI/12,e=el*Math.PI/180,x=X+Math.cos(a)*Math.cos(e)*d,y=Y+Math.sin(a)*Math.cos(e)*d,z=Z+50+Math.sin(e)*d;
  const sc=d*.45-Math.abs(Math.abs(k)-2)*13-Math.abs(el-18)*1.3;if(best&&sc<=best.sc)continue;
  if(!clear(X,Y,Z+62,x,y,z)||!clear(X,Y,Z+20,x,y,z)||!free(x,y,z))continue;best={sc,x,y,z}}
 if(!best){bad++;continue}const fx=X+Math.cos(yaw*Math.PI/180)*50,fy=Y+Math.sin(yaw*Math.PI/180)*50,dx=fx-best.x,dy=fy-best.y,dz=Z+48-best.z;
 out[id]=[+best.x.toFixed(1),+best.y.toFixed(1),+best.z.toFixed(1),+(-Math.atan2(dz,Math.hypot(dx,dy))*180/Math.PI).toFixed(2),+(Math.atan2(dy,dx)*180/Math.PI).toFixed(2)]}
fs.writeFileSync(F,JSON.stringify(out));console.log(m,'views',Object.keys(out).length,'none for',bad);process.exit(0);`);
await import(`./_pc_${process.argv[3]||''}${process.argv[2]}.mjs`);
