"""One self-contained page with the most doubtful clips, for a person to mark. Usage (from F:/cs2-data): python code/review_page.py <site folder> <out.html> [how many]"""
import sys,json,base64,html,os
site,out=sys.argv[1:3]; n=int(sys.argv[3]) if len(sys.argv)>3 else 40
s=open('site/data.js',encoding='utf8').read(); a='window.OPENING_BOOK='; X=json.loads(s[s.index(a)+len(a):].strip().rstrip(';'))['maps']; T={l['id']:(m[3:],l) for m,M in X.items() for l in M['lineups']}
R=json.load(open('data/capture/results.json')); D=json.load(open('data/capture/doubt.json')); rows=[]; e=html.escape
MAP=dict(dust2='Dust 2')
for o in D:
    if len(rows)>=n: break
    i=o['id']; m,l=T[i]; f=f'{site}/clips/{m}/{i}.mp4'
    if not os.path.exists(f): continue
    how=R[i].get('how') or l; mv={'stand':'Stand still','walk':'Walk','run':'Run'}.get(how['move'],how['move']); d='' if how['move']=='stand' else ' '+(how.get('dir') or 'forward').replace('-',' and ')
    btn={'left':'left click','right':'right click','both':'both buttons'}[l['btn']]; act=f"{mv}{d}, {'jump throw' if how['jump'] else 'throw'}, {btn}"
    rows.append(f'''<li data-id="{i}"><h2>{len(rows)+1}. {e(l['name'])}</h2><p class="m">{MAP.get(m,m.title())}, {l['side'].upper()} side. {e(act)}.</p>
<video muted loop playsinline controls preload="metadata" src="data:video/mp4;base64,{base64.b64encode(open(f,'rb').read()).decode()}"></video>
<ul class="w">{''.join(f'<li>{e(w)}</li>' for w in o['why'])}</ul>
<div class="b" role="group" aria-label="Your verdict"><button data-v="Good">Good</button><button data-v="Wrong">Wrong</button><button data-v="Not useful">Not useful</button><button data-snap>I see the crosshair snap</button></div>
<input type="text" placeholder="Note, then Enter for the next clip" aria-label="Note for {e(l['name'])}"></li>''')
page='''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Clips to check</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#2b2d2d;color:#eceeed;font:16px/1.5 system-ui,sans-serif}main{max-width:720px;margin:0 auto;padding:24px 16px 120px}
h1{font-size:26px;margin:0 0 8px}ol{list-style:none;margin:28px 0 0;padding:0}ol>li{padding:24px 0;border-top:1px solid #454848}h2{font-size:18px;margin:0}.m{margin:2px 0 12px;color:#b9bebc}
video{width:100%;aspect-ratio:16/9;border-radius:10px;background:#000;display:block}.w{margin:12px 0;padding-left:20px;color:#d5d8d6}.b{display:flex;gap:8px;flex-wrap:wrap}
button{font:inherit;color:inherit;background:#1b1d1d;border:1px solid #565a59;border-radius:8px;padding:10px 16px;min-height:44px;cursor:pointer}button[aria-pressed=true]{background:#eceeed;color:#1b1d1d;border-color:#eceeed}
input,textarea{width:100%;margin-top:10px;font:inherit;color:inherit;background:#1b1d1d;border:1px solid #565a59;border-radius:8px;padding:10px 12px}button:focus-visible,input:focus-visible{outline:2px solid #8fc7ff;outline-offset:2px}
footer{position:fixed;inset:auto 0 0;background:#1b1d1d;border-top:1px solid #454848;padding:12px 16px}footer div{max-width:720px;margin:0 auto;display:flex;gap:12px;align-items:center;justify-content:space-between}#t{display:none;height:140px}
</style></head><body><main><h1>Clips to check</h1><p>The most doubtful first. None of these are waiting to be recorded again. Look for the crosshair moving in the first second. Type a note and press Enter for the next clip, or just Enter to skip. Shift+Enter goes back. After the last clip, Enter copies your notes to paste into the chat.</p><textarea id="t" readonly aria-label="Your notes"></textarea><ol>'''+'\n'.join(rows)+'''</ol></main><footer><div><span id="n">0 marked</span><button id="c">Copy my notes</button></div></footer><script>
const K='clips-to-check',S=(()=>{try{return JSON.parse(localStorage.getItem(K))||{}}catch{return{}}})(),L=[...document.querySelectorAll('li[data-id]')],n=document.getElementById('n'),t=document.getElementById('t'),c=document.getElementById('c');
const text=()=>L.map(l=>[l.dataset.id,S[l.dataset.id]]).filter(([,s])=>s&&(s.v||s.snap||s.t)).map(([i,s])=>i+': '+[s.v,s.snap&&'crosshair snap',s.t].filter(Boolean).join(', ')).join('\\n');
const draw=()=>{for(const l of L){const s=S[l.dataset.id]||{};l.querySelectorAll('[data-v]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.v===s.v));l.querySelector('[data-snap]').setAttribute('aria-pressed',!!s.snap);}n.textContent=(text()?text().split('\\n').length:0)+' marked';try{localStorage.setItem(K,JSON.stringify(S))}catch{}};
for(const l of L){const i=l.dataset.id,q=l.querySelector('input');q.value=S[i]?.t||'';q.oninput=()=>{(S[i]??={}).t=q.value.trim();draw()};l.querySelector('[data-snap]').onclick=()=>{const s=S[i]??={};s.snap=!s.snap;draw()};l.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>{const s=S[i]??={};s.v=s.v===b.dataset.v?'':b.dataset.v;draw()})}
c.onclick=async()=>{const x=text();if(!x){n.textContent='Nothing marked yet';return}t.value=x;t.style.display='block';try{await navigator.clipboard.writeText(x);n.textContent='Copied'}catch{t.scrollIntoView();t.focus();t.select();n.textContent='Select the text at the top and copy it'}};
new IntersectionObserver(E=>E.forEach(e=>e.isIntersecting?e.target.play().catch(()=>{}):e.target.pause()),{threshold:.6}).observe||0;const o=new IntersectionObserver(E=>E.forEach(e=>e.isIntersecting?e.target.play().catch(()=>{}):e.target.pause()),{threshold:.6});document.querySelectorAll('video').forEach(v=>o.observe(v));draw();
// Rapid fire: Enter = next clip, Shift+Enter = back, and a mouse click on a verdict puts the cursor back in the note.
let cur=0;const foot=document.querySelector('footer');
const go=i=>{if(i<0)return;if(i>=L.length){c.focus();n.textContent='That was the last one. Press Enter to copy.';return}
cur=i;const l=L[i],v=l.querySelector('video');l.scrollIntoView({block:'start'});const over=l.getBoundingClientRect().bottom-foot.getBoundingClientRect().top;if(over>0)scrollBy(0,over);v.currentTime=0;l.querySelector('input').focus({preventScroll:true})};
L.forEach((l,i)=>{l.addEventListener('focusin',()=>{cur=i});l.querySelectorAll('button').forEach(b=>b.addEventListener('click',e=>{if(e.detail)l.querySelector('input').focus({preventScroll:true})}))});
document.addEventListener('keydown',e=>{if(e.isComposing||e.ctrlKey||e.altKey||e.metaKey||e.target===t||e.target.closest?.('button'))return;
if(e.key==='Enter'){e.preventDefault();if(!e.repeat)go(cur+(e.shiftKey?-1:1))}else if(e.key.length===1&&e.key!==' '&&e.target===document.body)L[cur].querySelector('input').focus({preventScroll:true})});
history.scrollRestoration='manual';const last=L.findLastIndex(l=>{const s=S[l.dataset.id];return s&&(s.v||s.snap||s.t)});go(Math.min(last+1,L.length-1));
</script></body></html>'''
page=page.replace("new IntersectionObserver(E=>E.forEach(e=>e.isIntersecting?e.target.play().catch(()=>{}):e.target.pause()),{threshold:.6}).observe||0;",'')
open(out,'w',encoding='utf8').write(page); print(len(rows),'clips',round(len(page)/1e6,1),'MB')
