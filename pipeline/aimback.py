"""Aim pictures without the smoke, for lineups where it is usually up only by the time the grenade lands. Run after recut.py, which makes them from the take with the smoke.
Usage (from F:/cs2-data): python code/aimback.py <site folder> [map]"""
import sys,json,collections,subprocess,io,os; sys.path.insert(0,'code')
import sync
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
out=sys.argv[1]; only=sys.argv[2] if len(sys.argv)>2 else None; P=json.load(open('data/capture/plain.json')); G=collections.defaultdict(list); n=0
for i,o in P.items():
    if not only or i.split('-')[0]==only: G[o['tag']].append(i)
def one(a):
    i,t,src=a; raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-ss',f'{t:.3f}','-i',src,'-frames:v','1','-vf','scale=1280:720:flags=lanczos','-f','image2pipe','-c:v','png','-'],capture_output=True).stdout
    f=f"{out}/img/{i.split('-')[0]}/{i}.webp"; Image.open(io.BytesIO(raw)).convert('RGB').save(f+'.tmp','WEBP',quality=66,method=6); os.replace(f+'.tmp',f); return 1
for tag,ids in G.items():
    t0=sync.cached(tag); E={e['id']:e for e in json.load(open(f'data/capture/{tag}_log.json')) if e['id'] in ids and 'aim' in e and e.get('alt')==P[e['id']]['alt'] and e.get('miss',9999)==P[e['id']]['miss']}
    assert len(E)==len(ids),(tag,set(ids)-set(E))
    with ThreadPoolExecutor(2) as ex: n+=sum(ex.map(one,[(i,e['aim']+.3-t0,f'data/capture/{tag}.mkv') for i,e in E.items()]))
print('clear aim pictures',n)
