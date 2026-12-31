import puppeteer from 'puppeteer-core';import fs from 'fs';
const b=await puppeteer.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});const p=await b.newPage();const err=[];p.on('pageerror',e=>err.push(e.message));p.on('requestfailed',r=>err.push('FAIL '+r.url()));p.on('console',m=>m.type()==='error'&&err.push(m.text()));
const U='file:///C:/Users/Chris/Desktop/cs2/index.html';await p.setViewport({width:1720,height:1000});await p.goto(U,{waitUntil:'load'});await new Promise(r=>setTimeout(r,500));await p.screenshot({path:'ui1.png'});
await p.evaluate(()=>document.querySelector('.pos').scrollIntoView());await new Promise(r=>setTimeout(r,500));await p.screenshot({path:'ui2.png'});
await p.click('.card');await new Promise(r=>setTimeout(r,500));await p.screenshot({path:'ui3.png'});await p.keyboard.press('ArrowRight');await p.keyboard.press('Escape');
await p.goto(U+'#nuke/ct/1');await p.reload();await new Promise(r=>setTimeout(r,400));await p.screenshot({path:'ui4.png'});
await p.setViewport({width:390,height:844});await p.reload();await new Promise(r=>setTimeout(r,400));await p.screenshot({path:'ui5.png'});console.log('mobile overflow',await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth));console.log('errors',err);await b.close();
