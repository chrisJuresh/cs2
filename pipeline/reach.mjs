// How far each look goes before a wall, a little to either side included: a crosshair on the edge of a corner is holding it. Looking down at open floor counts as open. Called by holdviews.py: node reach.mjs <map>
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));
fs.writeFileSync(`_re_${process.argv[2]}.mjs`,s+`
const F=ROOT+'data/holdviews/de_'+m,raw=fs.readFileSync(F+'.rays'),A=new Float32Array(raw.buffer,raw.byteOffset,raw.length/4),n=A.length/5,out=new Float32Array(n),Q=Math.PI/180;
for(let i=0;i<n;i++){const [x,y,z,p,w]=A.subarray(i*5,i*5+5);let best=0;for(const o of[0,-3,3]){const a=(w+o)*Q,b=p*Q;ray.origin.set(x,y,z+62);ray.direction.set(Math.cos(b)*Math.cos(a),Math.cos(b)*Math.sin(a),-Math.sin(b));const h=bvh.raycastFirst(ray,T.DoubleSide,0,1e4);const d=!h?1e4:Math.abs(h.face.normal.z)>.7&&p>0?1e3:h.distance;if(d>best)best=d;if(best>900)break}out[i]=best}
fs.writeFileSync(F+'.reach',Buffer.from(out.buffer));process.exit(0);`);
await import(`./_re_${process.argv[2]}.mjs`);
