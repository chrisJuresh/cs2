import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});const U='file:///C:/Users/Chris/Desktop/cs2/index.html';
const maps=['mirage','dust2','inferno','nuke','ancient','anubis','cache','overpass','train','vertigo'];let bad=[],n=0,imgs=0,dl=0;
await Promise.all(maps.map(async m=>{const p=await b.newPage();await p.setViewport({width:1500,height:950});p.on('pageerror',e=>bad.push(m+' '+e.message));p.on('requestfailed',r=>bad.push('FAIL '+r.url()));
 for(const s of ['ct','t'])for(let i=1;i<=6;i++){await p.goto('about:blank');await p.goto(`${U}#${m}/${s}/${i}`,{waitUntil:'load'});
  const r=await p.evaluate(async()=>{const im=[...document.images];im.forEach(x=>x.loading='eager');await Promise.all(im.map(x=>x.decode().catch(()=>{})));
   const o={h:document.querySelector('#detail h2,#detail h3')?.textContent,cards:document.querySelectorAll('.card').length,broken:im.filter(x=>!x.naturalWidth).map(x=>x.src),im:im.length,lv:getComputedStyle(document.querySelector('#levels')).display,over:document.documentElement.scrollWidth-innerWidth,undef:/undefined|NaN|null/.test(document.body.innerText),dl:0,out:0};
   const vb=document.querySelector('#radar svg').viewBox.baseVal;for(const c of document.querySelectorAll('#radar .pin')){const t=c.transform.baseVal[0].matrix;if(t.e<vb.x||t.f<vb.y||t.e>vb.x+vb.width||t.f>vb.y+vb.height)o.out++}
   for(const c of [...document.querySelectorAll('.card')]){c.click();const d=document.querySelector('#dlg');if(!d.open||/undefined|NaN|null/.test(d.innerText)||!/setpos/.test(d.innerText+d.innerHTML))o.undef='dialog '+c.dataset.l;const di=[...d.querySelectorAll('img')];await Promise.all(di.map(x=>x.decode().catch(()=>{})));di.filter(x=>!x.naturalWidth).forEach(x=>o.broken.push(x.src));o.dl++;d.close()}return o});
  n++;imgs+=r.im;dl+=r.dl;const two=['nuke','train','vertigo'].includes(m);
  if(!r.cards||r.broken.length||r.over>0||r.undef||r.out||(r.lv!=='none')!==two)bad.push([m,s,i,JSON.stringify(r)])}
 await p.close()}));
console.log('views',n,'images',imgs,'dialogs',dl,'problems',bad.length,bad.slice(0,8));await b.close();
