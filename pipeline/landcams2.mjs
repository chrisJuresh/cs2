// Several clear viewpoints for landings whose first camera was blocked. Usage (from F:/cs2-data/render): node landcams2.mjs <map>  ->  data/capture/<map>_cams2.json  {id: [[x,y,z,pitch,yaw], ...]}
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));
fs.writeFileSync(`_lc2_${process.argv[2]}.mjs`,s+`
const S=JSON.parse(fs.readFileSync(ROOT+'data/site3.json'))['de_'+m],out={},want=new Set(Object.values(JSON.parse(fs.readFileSync(ROOT+'data/capture/reshoot.json'))).flat()),old=JSON.parse(fs.readFileSync(ROOT+'data/capture/'+m+'_cams.json'));
for(const id of Object.keys(JSON.parse(fs.readFileSync(ROOT+'data/capture/misses2.json'))))if(!old[id])want.add(id);
const room=(x,y,z,r)=>[[r,0,0],[-r,0,0],[0,r,0],[0,-r,0],[0,0,r*.7],[0,0,-r*.7]].every(d=>clear(x,y,z,x+d[0],y+d[1],z+d[2]));let none=[];
for(const l of S.lineups){if(!want.has(l.id))continue;const [X,Y,Z]=l.land,h=l.type==='smoke'?[20,60,110]:[12,30,55],w=l.type==='smoke'?70:45,tz=Z+h[1];
 const pts=[];for(const z of h){pts.push([X,Y,Z+z]);for(let k=0;k<6;k++){const p=[X+Math.cos(k*Math.PI/3)*w,Y+Math.sin(k*Math.PI/3)*w,Z+z];if(clear(X,Y,tz,...p))pts.push(p)}}
 const b0=Math.atan2(l.stand[1]-Y,l.stand[0]-X),C=[],o=old[l.id];
 for(let k=0;k<24;k++)for(const el of [2,10,18,28,40,55,72])for(const d of [460,360,280,210,160,120]){const a=b0+k*Math.PI/12,e=el*Math.PI/180,x=X+Math.cos(a)*Math.cos(e)*d,y=Y+Math.sin(a)*Math.cos(e)*d,z=tz+Math.sin(e)*d;
  if(z<Z+18||(o&&Math.hypot(x-o[0],y-o[1],z-o[2])<140)||!clear(X,Y,tz,x,y,z)||!room(x,y,z,d<200?14:26))continue;
  const vis=pts.filter(p=>clear(...p,x,y,z)).length/pts.length,off=Math.min(k,24-k);C.push({x,y,z,a,sc:vis*260-Math.abs(d-(l.type==='smoke'?330:240))*.35-Math.abs(el-22)*1.4-off*3,vis})}
 C.sort((p,q)=>q.sc-p.sc);const P=[];for(const c of C)if(P.length<4&&P.every(p=>Math.hypot(p.x-c.x,p.y-c.y,p.z-c.z)>150))P.push(c);
 if(!P.length){none.push(l.id);continue}
 out[l.id]=P.map(c=>{const dx=X-c.x,dy=Y-c.y,dz=tz-c.z;return[+c.x.toFixed(1),+c.y.toFixed(1),+c.z.toFixed(1),+(-Math.atan2(dz,Math.hypot(dx,dy))*180/Math.PI).toFixed(2),+(Math.atan2(dy,dx)*180/Math.PI).toFixed(2),+c.vis.toFixed(2)]})}
fs.writeFileSync(ROOT+'data/capture/'+m+'_cams2.json',JSON.stringify(out));console.log(m,'new views',Object.keys(out).length,'none for',none.join(' '));`);
await import(`./_lc2_${process.argv[2]}.mjs`);fs.unlinkSync(`_lc2_${process.argv[2]}.mjs`);
