// First enemy contact: for every player in every round, the first moment an enemy is inside their view and nothing solid or smoky is between them.
// Usage (from F:/cs2-data/render): node contact.mjs <map> [shard shards]   reads data/contact/de_<map>.{bin,json} and the collision mesh, adds to data/seen/contact/<map>.*.json, which seen.py turns into data/contact/<map>_contacts.json. DIR=contact_rest does the same for the rounds that are not full buys
import fs from 'fs';import * as T from 'three';import {MeshBVH} from 'three-mesh-bvh';
const m=process.argv[2],SH=+(process.argv[3]||0),NS=+(process.argv[4]||1),ROOT=process.env.ROOT||'F:/cs2-data/',DIR=process.env.DIR||'contact',N=601,EYE=64,WIN=2; // the enemy must stay visible for two samples (a quarter second), unless one of the two dies first
const buf=fs.readFileSync(`${ROOT}vrf/phys/${m}/maps/de_${m}/world_physics_physics.glb`),jl=buf.readUInt32LE(12),J=JSON.parse(buf.subarray(20,20+jl)),B0=20+jl+8;
// see-through surfaces do not block sight: fences, glass, railings, player and grenade clips
const OPEN=/clip|chainlink|glass|window|sky|audioblocker|ladder|passbullets|trigger|railing|metalgrate/i;
const acc=i=>{const a=J.accessors[i],v=J.bufferViews[a.bufferView],o=B0+(v.byteOffset||0)+(a.byteOffset||0),C={5126:[Float32Array,4],5125:[Uint32Array,4],5123:[Uint16Array,2]}[a.componentType],n=a.count*({SCALAR:1,VEC3:3}[a.type]);return new C[0](buf.buffer.slice(buf.byteOffset+o,buf.byteOffset+o+n*C[1]))};
let pos=[],idx=[],base=0,used=[];
for(const n of J.nodes){if(n.mesh==null)continue;if(OPEN.test(n.name)&&!/blocklos/.test(n.name))continue;used.push(n.name);for(const p of J.meshes[n.mesh].primitives){const P=acc(p.attributes.POSITION),I=acc(p.indices);pos.push(P);idx.push([I,base]);base+=P.length/3}}
const V=new Float32Array(base*3);let o=0;for(const p of pos){V.set(p,o);o+=p.length}const L=idx.reduce((a,[i])=>a+i.length,0),I=new Uint32Array(L);o=0;for(const [i,b] of idx)for(const v of i)I[o++]=v+b;
const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(V,3));g.setIndex(new T.BufferAttribute(I,1));const bvh=new MeshBVH(g);
const ray=new T.Ray();let casts=0;
const clear=(ax,ay,az,bx,by,bz)=>{casts++;const dx=bx-ax,dy=by-ay,dz=bz-az,d=Math.hypot(dx,dy,dz);ray.origin.set(ax,ay,az);ray.direction.set(dx/d,dy/d,dz/d);const h=bvh.raycastFirst(ray,T.DoubleSide,0,d-4);return !h};
const smoke=(S,f,ax,ay,az,bx,by,bz)=>{for(const [a,b,x,y,z] of S){if(f<a+6||f>b-8)continue;const dx=bx-ax,dy=by-ay,dz=bz-az,l=dx*dx+dy*dy+dz*dz,cx=x-ax,cy=y-ay,cz=z+55-az,t=Math.max(0,Math.min(1,(cx*dx+cy*dy+cz*dz)/l)),ex=cx-t*dx,ey=cy-t*dy,ez=(cz-t*dz)*1.25;if(ex*ex+ey*ey+ez*ez<125*125)return true}return false};
const meta=JSON.parse(fs.readFileSync(`${ROOT}data/${DIR}/de_${m}.json`)),raw=fs.readFileSync(`${ROOT}data/${DIR}/de_${m}.bin`),D=new Float32Array(raw.buffer,raw.byteOffset,raw.length/4);
const KEEP=`${ROOT}data/seen/${DIR}/`;fs.mkdirSync(KEEP,{recursive:true}); // rounds looked at before are not looked at again: one file per run, round -> its contacts
const had=new Set();for(const f of fs.readdirSync(KEEP))if(f.startsWith(m+'.')&&f.endsWith('.json'))for(const k in JSON.parse(fs.readFileSync(KEEP+f)))had.add(k);
const out=[],mine={},t0=Date.now(),R=Math.PI/180;let fresh=0;
meta.forEach((M,r)=>{const key=M.map_uid+'|'+M.real_round;let h=0;for(const c of key)h=(h*31+c.charCodeAt(0))>>>0;if(h%NS!==SH||had.has(key))return;fresh++;const from=out.length;const at=(f,p)=>((r*N+f)*10+p)*6;
 const vis=(f,p,q)=>{const a=at(f,p),b=at(f,q);if(!(D[a+5]>0&&D[b+5]>0))return false;const x=D[a],y=D[a+1],z=D[a+2]+EYE,yw=D[a+4]*R,pt=D[a+3]*R,dx=D[b]-x,dy=D[b+1]-y,dz=D[b+2]+58-z,h=Math.hypot(dx,dy);
  let da=Math.abs(Math.atan2(dy,dx)-yw)%(2*Math.PI);if(da>Math.PI)da=2*Math.PI-da;if(da>=45*R||Math.abs(-Math.atan2(dz,h)-pt)>=34*R)return false;
  return (clear(x,y,z,D[b],D[b+1],D[b+2]+62)||clear(x,y,z,D[b],D[b+1],D[b+2]+40)||clear(x,y,z,D[b],D[b+1],D[b+2]+15))&&!smoke(M.smokes,f,x,y,z,D[b],D[b+1],D[b+2]+55)};
 const dead=(f,p)=>f<N&&!(D[at(f,p)+5]>0);
 for(let p=0;p<10;p++){let hit=null; // look four times a second, then settle the exact sample at eight
  for(let f=4;f<N&&!hit;f+=2){if(dead(f,p))break;
   for(let q=p<5?5:0,e=q+5;q<e;q++){if(!vis(f,p,q))continue;const f0=vis(f-1,p,q)?f-1:f;
    if(f0<f||(f+1<N&&vis(f+1,p,q))||[1,2,3].some(k=>dead(f+k,q)||dead(f+k,p))){if(!hit||f0<hit[0])hit=[f0,q]}}}
  if(hit){const [f0,q]=hit,c=at(f0,p),v=at(f0,q);let off=(Math.atan2(D[v+1]-D[c+1],D[v]-D[c])/R-D[c+4])%360;if(off>180)off-=360;if(off<-180)off+=360;
   out.push([M.map_uid,M.real_round,M.ids[p],p<5?'ct':'t',f0/8,...[0,1,2,3,4].map(k=>+D[c+k].toFixed(2)),M.ids[q],...[0,1,2,3,4].map(k=>+D[v+k].toFixed(2)),+off.toFixed(1)])}}mine[key]=out.slice(from)});
if(fresh){const f=`${KEEP}${m}.${Date.now()}.${SH}`;fs.writeFileSync(f+'.part',JSON.stringify(mine));fs.renameSync(f+'.part',f+'.json')}
console.log(m,'tris',L/3|0,'rounds',meta.length,'new here',fresh,'contacts',out.length,'casts',casts,((Date.now()-t0)/1000).toFixed(0)+'s');
