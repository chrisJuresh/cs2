import http from 'http';import fs from 'fs';import path from 'path';import puppeteer from 'puppeteer-core';
const ROOT=path.resolve('.'),GLB=path.resolve('../vrf/glb');
export async function boot(){const mt={'.html':'text/html','.js':'text/javascript','.glb':'model/gltf-binary','.png':'image/png','.bin':'application/octet-stream'};
 const s=http.createServer((q,r)=>{let u=decodeURIComponent(q.url.split('?')[0]);const base=u.startsWith('/glb/')?GLB:ROOT;const f=path.join(base,u.replace('/glb/','/'));if(!f.startsWith(base)||!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':mt[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(r)});
 await new Promise(k=>s.listen(0,'127.0.0.1',k));
 const b=await puppeteer.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--js-flags=--max-old-space-size=8192'],protocolTimeout:600000});
 const p=await b.newPage();p.on('pageerror',e=>console.log('PAGEERR',e.message));await p.goto(`http://127.0.0.1:${s.address().port}/page.html`);await p.waitForFunction('window.ready');
 return {p,close:async()=>{await b.close();s.close()}}}
export const save=(u,f)=>fs.writeFileSync(f,Buffer.from(u.split(',')[1],'base64'));
