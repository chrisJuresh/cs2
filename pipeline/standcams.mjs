// Third-person cameras for "where to stand": behind and a little above the player, looking the way they throw, with their whole body and feet in clear view.
// Usage (from F:/cs2-data/render): node standcams.mjs <map>  ->  data/capture/<map>_stand.json  {id: {at:[x,y,z feet], yaw, pitch, duck, cams:[[world yaw, down, distance, share of body seen], ...]}}
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));const tmp=`_sc_${process.argv[2]}.mjs`;
fs.writeFileSync(tmp,s+`
const S=JSON.parse(fs.readFileSync(ROOT+'data/site3.json'))['de_'+m],B=JSON.parse(fs.readFileSync(ROOT+'data/capture/results.json')),F=ROOT+'data/capture/'+m+'_stand.json',XO=!!process.env.EXACT,old=XO?JSON.parse(fs.readFileSync(F)):{},out={...old},Q=Math.PI/180,none=[],moved=[];let low=0;
if(XO){const X=JSON.parse(fs.readFileSync(ROOT+'data/capture/exact.json'));S.lineups=S.lineups.filter(l=>X[l.id]&&B[l.id]&&B[l.id].alt==='x').map(l=>({...l,pitch:X[l.id].pitch,yaw:X[l.id].yaw,crouch:X[l.id].duck,ladder:X[l.id].ladder}))}          // only the throws exact.py worked out again, with their new spot, aim and stance
const room=(x,y,z,r)=>[[r,0,0],[-r,0,0],[0,r,0],[0,-r,0],[0,0,r],[0,0,-r]].every(d=>clear(x,y,z,x+d[0],y+d[1],z+d[2]));
const reach=(ax,ay,az,ux,uy,uz)=>{ray.origin.set(ax,ay,az);ray.direction.set(ux,uy,uz);const h=bvh.raycastFirst(ray,T.DoubleSide,0,1500);return h?h.distance:1500};
for(const l of S.lineups){const b=B[l.id]||{},[X,Y,Z]=b.start||b.spot||(l.runup&&Math.hypot(l.runup[0]-l.stand[0],l.runup[1]-l.stand[1])<260?l.runup:l.stand),eye=l.crouch?46:64,a0=l.yaw*Q,rx=Math.sin(a0),ry=-Math.cos(a0),hd=eye-2;
 const body=[[0,0,hd],[0,0,eye*.72],[0,0,eye*.45],[rx*9,ry*9,eye*.65],[-rx*9,-ry*9,eye*.65],[rx*6,ry*6,5],[-rx*6,-ry*6,5],[0,0,18]].map(p=>[X+p[0],Y+p[1],Z+p[2]]),C=[];
 for(let k=-11;k<=12;k++)for(const el of [6,12,18,26,36,48])for(const d of [105,130,155,185,220]){const turn=k*15,a=a0+Math.PI+turn*Q,e=el*Q,x=X+Math.cos(a)*Math.cos(e)*d,y=Y+Math.sin(a)*Math.cos(e)*d,z=Z+eye+Math.sin(e)*d;
  if(!clear(X,Y,Z+eye,x,y,z)||!room(x,y,z,9))continue;
  const vis=body.filter(p=>clear(...p,x,y,z)).length/body.length,ux=(X-x)/d,uy=(Y-y)/d;            // how far past the player the picture reaches: a wall right behind them says little about where they are
  const deep=[-22,0,22].map(t=>{const c=Math.cos(t*Q),q=Math.sin(t*Q);return Math.min(700,reach(X,Y,Z+eye,(ux*c-uy*q),(ux*q+uy*c),-.12))}).reduce((p,q)=>p+q,0)/3;
  C.push({a,el,d,vis,sc:vis*400-Math.abs(Math.abs(turn)-25)*.9-(Math.abs(turn)>90?60:0)-Math.abs(el-17)*1.6-Math.abs(d-150)*.35+deep*.09})}
 C.sort((p,q)=>q.sc-p.sc);const P=[];for(const c of C)if(P.length<3&&P.every(p=>Math.abs(Math.atan2(Math.sin(p.a-c.a),Math.cos(p.a-c.a)))>.5))P.push(c);
 if(!P.length){none.push(l.id)}else if(P[0].vis<.8)low++;
 out[l.id]={at:[X,Y,Z].map(v=>+v.toFixed(2)),side:l.side,yaw:l.yaw,pitch:l.pitch,duck:!!l.crouch,type:l.type,...(l.ladder?{ladder:true}:{}),cams:P.map(c=>[+(((c.a/Q+180)%360+540)%360-180).toFixed(1),c.el,c.d,+c.vis.toFixed(2)])}}
if(XO){for(const l of S.lineups){const o=old[l.id],n=out[l.id];if(!o||o.duck!==n.duck||Math.hypot(o.at[0]-n.at[0],o.at[1]-n.at[1],o.at[2]-n.at[2])>5||Math.abs((o.yaw-n.yaw+540)%360-180)>2.5)moved.push(l.id)}fs.writeFileSync(ROOT+'data/capture/'+m+'_standnew.json',JSON.stringify(moved));console.log('need a new picture',moved.length,'of',S.lineups.length)}
fs.writeFileSync(F,JSON.stringify(out));console.log(m,Object.keys(out).length,'lineups, body partly hidden in',low,'| no camera for',none.join(' ')||'none');`);
await import('./'+tmp);fs.unlinkSync(tmp);
