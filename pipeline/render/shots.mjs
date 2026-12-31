import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,protocolTimeout:15000});const U='file:///F:/cs2-data/draft/index.html';
const T=[['a_train','#train/t/positions/2',1500,1000],['a_target','#mirage/t/utility/0',1500,1000,async p=>p.evaluate(()=>{const e=document.querySelectorAll('.tgts [data-g]');e[0]&&e[0].click();return e.length})],
['a_search','#mirage/t/utility/all',1500,1000,async p=>{await p.keyboard.press('/');await p.keyboard.type('window smoke');return p.evaluate(()=>document.querySelectorAll('.card').length)}],
['a_dlg','#mirage/t/utility/all',1500,1000,async p=>{await p.evaluate(()=>document.querySelector('.card').click());return p.evaluate(()=>!!document.querySelector('dialog[open]'))}],['a_phone','#mirage/ct/positions/4',390,844],['a_phone2','#mirage/t/utility/all',390,844]];
for(const [n,h,w,ht,f] of T){const p=await b.newPage();const t=Date.now();try{await p.setViewport({width:w,height:ht});p.on('pageerror',e=>console.log('ERR',n,e.message));await p.goto(U+h,{waitUntil:'domcontentloaded',timeout:12000});await new Promise(r=>setTimeout(r,400));const r=f?await f(p):'';await new Promise(r=>setTimeout(r,400));await p.screenshot({path:'render/'+n+'.png'});
const ov=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);console.log(n,'ok',r,'overflow',ov,Date.now()-t,'ms')}catch(e){console.log(n,'FAIL',e.message)}await p.close().catch(()=>{})}
await b.close();
