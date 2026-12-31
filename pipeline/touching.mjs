// What a player on each spot is pressed against: a corner fixes the spot, one wall fixes it one way, nothing leaves it open.
// Usage (from F:/cs2-data/render): node touching.mjs <map>  ->  data/capture/<map>_touch.json {id: "corner"|"wall"|"open"}
import fs from 'fs';
let s=fs.readFileSync('contact3.mjs','utf8');s=s.slice(0,s.indexOf('const meta='));const tmp=`_to_${process.argv[2]}.mjs`;
fs.writeFileSync(tmp,s+`
const D=JSON.parse(fs.readFileSync(ROOT+'data/capture/'+m+'_stand.json')),S=JSON.parse(fs.readFileSync(ROOT+'data/site3.json'))['de_'+m],out={},n={};
const hit=(x,y,z,dx,dy)=>{ray.origin.set(x,y,z);ray.direction.set(dx,dy,0);return !!bvh.raycastFirst(ray,T.DoubleSide,0,19)};   // the player is a box 32 wide, square to the map
for(const l of S.lineups){const [X,Y,Z]=D[l.id].at,side=(dx,dy)=>[-13,0,13].some(o=>[22,38,54].some(h=>hit(X+(dx?0:o),Y+(dy?0:o),Z+h,dx,dy)));
 const ew=side(1,0)||side(-1,0),ns=side(0,1)||side(0,-1);out[l.id]=ew&&ns?'corner':ew||ns?'wall':'open';
 const k=(l.spawn?'spawn':D[l.id].at[0]!==undefined&&JSON.parse('0')||l.move!=='stand'?'moving':'still')+' '+out[l.id];n[k]=(n[k]||0)+1}
fs.writeFileSync(ROOT+'data/capture/'+m+'_touch.json',JSON.stringify(out));console.log(m,JSON.stringify(n));`);
await import('./'+tmp);fs.unlinkSync(tmp);
