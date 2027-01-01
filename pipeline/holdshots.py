"""A picture of the view usually held from every small dot, with the smokes that are nearly always up in it.
Usage (from F:/cs2-data): python code/holdshots.py <map>   film  ->  data/capture/hold_<map>.mkv, _log.json;     python code/holdshots.py <map> cut <site>   ->  <site>/img/<map>/hold-<id>-view.webp
Reads data/holdviews/de_<map>.json; a second view is <id>-view2. Without IDS it films only the dots that have no picture yet of the same view and smokes (data/holdviews/shot_<map>.json). A smoke is dropped straight down where the pros' smokes land, and left to fill out before the picture. IDS=a,b does only those, TAG names the film."""
import sys; sys.path.insert(0,'code')
import json,os,time,cs2,props
m=sys.argv[1]; ids=os.environ.get('IDS'); TAG=os.environ.get('TAG') or 'hold_'+m
def film():
    from capture import load,team,place,spot,SLOT,noclip,swing
    D=json.load(open(os.environ.get('VIEWS') or f'data/holdviews/de_{m}.json')); L=[(i+('-view2' if k else '-view'),v) for i,h in D.items() for k,v in enumerate(h['views']) if not ids or i in ids.split(',')]; done=f'data/holdviews/shot_{m}.json'; old=json.load(open(done)) if os.path.exists(done) else {}; L=[(i,v) for i,v in L if ids or old.get(i)!=[v['me'],v['smokes']]]; L.sort(key=lambda x:(x[0].split('-')[0],len(x[1]['smokes'])>0)); log=[]; p=None; side=None
    if not L: return print(m,'nothing new to film')
    c=cs2.attach()
    for i,h in L:
        sd=i.split('-')[0]
        if sd!=side:
            (load if side is None else team)(c,*([m,sd] if side is None else [sd])); side=sd
            if p is None: p=cs2.record(f'data/capture/{TAG}.mkv'); time.sleep(1.5)
            c('give '+('weapon_m4a1' if sd=='ct' else 'weapon_ak47')); time.sleep(1); c('firstperson; r_drawviewmodel 1'); time.sleep(3)
        c('-attack; -attack2; -duck; ent_remove_all smokegrenade_projectile'); sm=h['smokes']
        if os.environ.get('DOORS'): swing(c,dict(stand=h['me'][:3],pitch=h['me'][3],yaw=h['me'][4],path=[]),os.environ['DOORS'])
        last=props.drop(c,[dict(kind='smoke',at=s) for s in sm])
        c('slot1'); x,y,z,pi,ya=h['me']; at=spot(c,[x,y,z]); place(c,at or [x,y,z],pi,ya); cut=time.time(); time.sleep(1.6); props.wait(last+1); log.append(dict(id=i,key=[h['me'],h['smokes']],cuts=[cut],t=time.time()-.1,smokes=len(sm),moved=None if at is None else round(sum((a-b)**2 for a,b in zip(at,[x,y,z]))**.5,1))); time.sleep(.15)
        print(i,'smokes',len(sm),'' if at else 'NO ROOM',flush=True); json.dump(log,open(f'data/capture/{TAG}_log.json','w'))
        if not c.alive: print('connection lost at',i,flush=True); break
    time.sleep(.6); c('ent_remove_all smokegrenade_projectile'); cs2.stop(p); print(m,'recorded',len(log),'hold pictures')
def cut(out):
    import sync,subprocess,io
    from PIL import Image
    log=json.load(open(f'data/capture/{TAG}_log.json')); t0=sync.cached(TAG); os.makedirs(f'{out}/img/{m}',exist_ok=True); n=0; F=f'data/holdviews/shot_{m}.json'; done=json.load(open(F)) if os.path.exists(F) else {}
    for e in log:
        raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',f"{e['t']-t0:.3f}",'-i',f'data/capture/{TAG}.mkv','-frames:v','1','-vf','scale=1280:720:flags=lanczos','-f','image2pipe','-c:v','png','-'],capture_output=True).stdout
        if not raw: print('FAILED',e['id']); continue
        f=f"{out}/img/{m}/hold-{e['id']}.webp"; Image.open(io.BytesIO(raw)).convert('RGB').save(f+'.tmp','WEBP',quality=72,method=6); os.replace(f+'.tmp',f); n+=1; done[e['id']]=e['key']
    json.dump(done,open(F,'w')); print(m,n,'of',len(log),'pictures')
if __name__=='__main__': cut(sys.argv[3]) if len(sys.argv)>2 else film()
