// A clear viewpoint on every landing spot, for the second half of each clip. Usage (from F:/cs2-data/render): node landcams.mjs <map>  ->  data/capture/<map>_cams.json
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));
fs.mkdirSync('../data/capture',{recursive:true});
fs.writeFileSync(`_lc_${process.argv[2]}.mjs`,s+`
const S=JSON.parse(fs.readFileSync(ROOT+'data/'+(process.env.SITE||'site2.frozen')+'.json'))['de_'+m],out={};let bad=0;
const free=(x,y,z)=>[[30,0,0],[-30,0,0],[0,30,0],[0,-30,0],[0,0,24],[0,0,-24]].every(d=>clear(x,y,z,x+d[0],y+d[1],z+d[2]));
for(const l of S.lineups){const [X,Y,Z]=l.land,tz=Z+(l.type==='smoke'?70:25),b0=Math.atan2(l.stand[1]-Y,l.stand[0]-X);let best=null;
 for(let k=0;k<16;k++)for(const el of [14,26,40,60])for(const d of [520,400,300,210]){const a=b0+k*Math.PI/8,e=el*Math.PI/180,x=X+Math.cos(a)*Math.cos(e)*d,y=Y+Math.sin(a)*Math.cos(e)*d,z=tz+Math.sin(e)*d;const off=Math.min(k,16-k);
  const sc=d*.55-off*14-Math.abs(el-24)*2.2;if(best&&sc<=best.sc)continue;
  if(!clear(X,Y,Z+30,x,y,z)||!clear(X,Y,tz+20,x,y,z)||!free(x,y,z))continue;best={sc,x,y,z}}
 if(!best){bad++;continue}const dx=X-best.x,dy=Y-best.y,dz=tz-best.z;out[l.id]=[+best.x.toFixed(1),+best.y.toFixed(1),+best.z.toFixed(1),+(-Math.atan2(dz,Math.hypot(dx,dy))*180/Math.PI).toFixed(2),+(Math.atan2(dy,dx)*180/Math.PI).toFixed(2)]}
fs.writeFileSync(ROOT+'data/capture/'+m+'_cams.json',JSON.stringify(out));console.log(m,'views',Object.keys(out).length,'none for',bad);`);
await import(`./_lc_${process.argv[2]}.mjs`);fs.unlinkSync(`_lc_${process.argv[2]}.mjs`);
