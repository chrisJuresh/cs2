"""Cut a position recording: the view as the first enemy appears, the spot itself, and a clip of the approach. A thin ring marks the enemy, who is often tiny.
Usage (from F:/cs2-data): python code/cut_pos.py <map> <site folder>"""
import sys; sys.path.insert(0,'code')
import json, os, subprocess, sync, io, math, poses, keep
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
m,out=sys.argv[1:3]; tag=sys.argv[3] if len(sys.argv)>3 else f'pos_{m}'; f=f'data/capture/{tag}.mkv'; L=json.load(open(f'data/capture/{tag}_log.json')); P=json.load(open('data/capture/paths.json')); SMOKE='_smoke_' in tag; P.update(json.load(open('data/capture/paths_smoke.json')) if SMOKE else {}); PEEK='_peek_' in tag; P.update(json.load(open('data/capture/paths_peek.json')) if PEEK else {}); t0=sync.cached(tag); pop=json.load(open(f'data/capture/{tag}_toasts.json')); redo=[]
for d in(f'{out}/img/{m}',f'{out}/clips/{m}'): os.makedirs(d,exist_ok=True)
def frame(t):
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',f'{t-t0:.3f}','-i',f,'-frames:v','1','-vf','scale=1280:720:flags=lanczos','-f','image2pipe','-c:v','png','-'],capture_output=True).stdout; return Image.open(io.BytesIO(r)).convert('RGB')
def where(me,foe,W=1280,H=720):
    """screen spot and size of the enemy, from the game's 106.26 degree wide view"""
    p,y=math.radians(me[3]),math.radians(me[4]); d=np.array([foe[0]-me[0],foe[1]-me[1],foe[2]+40-(me[2]+64)]); F=np.array([math.cos(p)*math.cos(y),math.cos(p)*math.sin(y),-math.sin(p)]); R=np.array([math.sin(y),-math.cos(y),0]); U=np.cross(R,F); z=d@F
    if z<10: return None
    k=W/2/math.tan(math.radians(106.26/2)); return W/2+d@R/z*k, H/2-d@U/z*k, max(16,48*k/z)
def one(e):
    base,_,alt=e['id'].partition('@'); v=P[f"{m}|{base}"+(f'@{alt}' if alt not in('','0') else '')]; c=v['contact']; w=where(v['me'][c],v['foe'][min(c+round(e.get('late',0)*8),len(v['foe'])-1)]); I=frame(e['still'])
    if w and 0<w[0]<1280 and 0<w[1]<720:
        big=I.resize((2560,1440)); x,y,r=[q*2 for q in w]; ImageDraw.Draw(big).ellipse((x-r,y-r,x+r,y+r),outline=(255,84,72),width=5); I=big.resize((1280,720),Image.LANCZOS)
    seen=None
    if 'empty' in e and w and 0<w[0]<1280 and 0<w[1]<720:                                    # is the enemy really in the picture, or behind something the map model lacks?
        a,b=[np.asarray(q).astype(int) for q in(frame(e['still']),frame(e['empty']))]; r=w[2]*.6; Y,X=np.ogrid[:720,:1280]; c1=(X-w[0])**2+(Y-w[1])**2<r*r; seen=float((np.abs(a-b).max(2)[c1]>28).mean())
    if (seen is not None and seen<.03) or any(e['start']-t0-1.5<p<e.get('stand',e['end'])-t0+1.5 for p in pop): redo.append((e['id'],'pop-up' if seen is None or seen>=.03 else 'hidden'))
    bad=bool(redo and redo[-1][0]==e['id'])
    if alt and (bad or base in PICK): return False,0
    if alt: PICK[base]=int(alt)
    keep.picture(I,f"{out}/img/{m}/{base}-view.webp",68)
    if 'stand' in e: keep.picture(frame(e['stand']),f"{out}/img/{m}/{base}-stand.webp",68)
    a=max(e['start'],e['contact']-3.2); o=f"{out}/clips/{m}/{base}-view.mp4"
    if 'pose' in e: print(e['id'],'steps found, delay, frames',poses.clip(f,t0,e,o),flush=True); return bool(w and 0<w[0]<1280 and 0<w[1]<720),os.path.getsize(o)
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',f'{a-t0:.3f}','-t',f"{e['end']-a:.3f}",'-i',f,'-vf','fps=30,scale=854:480:flags=lanczos,format=yuv420p','-an',*keep.raw(o)],check=True); x=keep.clip(o,['-c:v','libx264','-preset','slow','-crf','30','-threads','2']); assert not x,(e['id'],x); return bool(w and 0<w[0]<1280 and 0<w[1]<720),os.path.getsize(o)
PICK={}
with ThreadPoolExecutor(1 if '_retake' in tag else 3) as ex: R=list(ex.map(one,L))
if '_retake' in tag:                                                             # which real example each retaken position now shows
    g=f'data/capture/pos_peek_{m}.json' if PEEK else 'data/capture/pos_smoke.json' if SMOKE else 'data/capture/pos_pick.json'; old=json.load(open(g)) if os.path.exists(g) else {}
    if SMOKE or PEEK:          # where the player and the enemy are in the round it shows, for the site's map
        for k,n in PICK.items(): v=P[f'{m}|{k}@{n}']; c=v['contact']; a,b=v['me'][c],v['foe'][min(c,len(v['foe'])-1)]; old[f'{m}|{k}']=dict(x=a[0],y=a[1],z=a[2],pitch=a[3],yaw=a[4],enemy=[b[0],b[1],b[2],b[4]],up=[u['kind'] for u in v.get('props',[])],**(dict(take=n,gun=v['gun']) if PEEK else {}))
    else: old.update({f'{m}|{k}':v for k,v in PICK.items()})
    json.dump(old,open(g,'w'))
print(m,len(R),'positions, enemy on screen in',sum(r[0] for r in R),'clip KB avg %.0f'%(sum(r[1] for r in R)/len(R)/1024),'redo',redo); json.dump(redo,open(f'data/capture/{tag}_redo.json','w'))
