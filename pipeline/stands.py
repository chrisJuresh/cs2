"""Third-person pictures of where to stand, one per lineup: a player on the spot with the grenade in hand, seen from behind and a little above.
Usage (from F:/cs2-data): python code/stands.py <map>            film every spot -> data/capture/stand_<map>.mkv, stand_<map>_log.json
                          python code/stands.py <map> cut <site>  write <site>/img/<map>/<id>-stand.webp
GROUND=1 does the other kind instead: the player's own view straight down, for spots no corner fixes, so you can line up on the ground -> <id>-ground.webp
Needs data/capture/<map>_stand.json from render/standcams.mjs, and <map>_touch.json from render/touching.mjs for GROUND. IDS=a,b,c does only those (and CAM=1 or 2 takes the second or third viewpoint)."""
import sys; sys.path.insert(0,'code')
import json,os,time,subprocess,io,cs2
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
m=sys.argv[1]; ids=os.environ.get('IDS'); G=bool(os.environ.get('GROUND')); KIND='ground' if G else 'stand'; TAG=os.environ.get('TAG') or KIND+'_'+m; N=int(os.environ.get('CAM',0))
def film():
    from capture import load,team,place,spot,SLOT
    import props; PROPS=props.wanted(m,'aim'); D=json.load(open(f'data/capture/{m}_stand.json')); CH={k:int(v) for f in('stand_choice','stand_choice2') for k,v in json.load(open(f'data/capture/{f}.json')).items()} if PROPS else {}          # the viewpoint picked by eye before
    for i in(json.load(open(f'data/capture/{m}_standnew.json')) if os.path.exists(f'data/capture/{m}_standnew.json') else []): CH.pop(i,0)          # a new spot has new viewpoints
    if PROPS and m=='ancient': A=json.load(open('data/capture/ancient_standalt.json')); D.update({i:A[i] for i in json.load(open('data/capture/stand_alt.json')) if i in A})
    c=cs2.attach(); log=[]; p=None
    if G: near=json.load(open(f'data/capture/{m}_touch.json')); want={l['id'] for l in json.load(open('data/site3.json'))['de_'+m]['lineups'] if l['move']!='stand' or not l['spawn']}; D={i:l for i,l in D.items() if i in want and near[i]!='corner'}
    L=[(i,l) for i,l in D.items() if l['cams'] and (not ids or i in ids.split(',')) and (not PROPS or i in PROPS)]; L.sort(key=lambda x:(x[1]['side'],x[1]['type'],x[1]['at']))
    side=None
    for i,l in L:
        if l['side']!=side:
            c('firstperson; -duck')
            if side is None and not os.environ.get('NOLOAD'): load(c,m,l['side'])
            else: team(c,l['side'])
            if p is None: p=cs2.record(f'data/capture/{TAG}.mkv'); time.sleep(1.5)
            c('firstperson; r_drawviewmodel 0' if G else 'thirdperson; cam_collision 0; cam_snapto 1'); c('fps_max 60'); side=l['side']; duck=False; time.sleep(4)          # let the match titles go
        full=props.drop(c,PROPS.get(i)) if not G and i in PROPS else 0
        if i in PROPS: c('thirdperson')
        y,el,d,_=l['cams'][min(CH.get(i,N),len(l['cams'])-1)]; at=l['at']; turn=(y-l['yaw']+180)%360-180
        if l['duck']!=duck: c('+duck' if l['duck'] else '-duck'); duck=l['duck']
        if G: l={**l,'pitch':89}
        else: c(f"thirdperson; {SLOT[l['type']]}; cam_idealdist {d}; cam_idealpitch {el-l['pitch']:.2f}; cam_idealyaw {turn:.2f}")
        bad=any('into world' in x for x in c.ask(f"setpos {at[0]:.2f} {at[1]:.2f} {at[2]+1:.2f}; setang {l['pitch']:.3f} {l['yaw']:.3f} 0; echo OBMARK",pat='OBMARK',limit=1)); cut=time.time()
        if PROPS and not bad: c(f"{SLOT[l['type']]}")
        if bad: at=spot(c,l['at']) or l['at']; place(c,at,l['pitch'],l['yaw']); cut=time.time()
        if l.get('ladder') and not bad: time.sleep(.25); c('+forward'); time.sleep(.06); c('-forward')          # take hold of the ladder
        if not at: print('no room to stand',i,flush=True); continue
        time.sleep(.5 if G else .75); props.wait(full)
        if full: c(SLOT[l['type']]); time.sleep(1.3)          # the game went back to the gun after the drop
        log.append(dict(id=i,cuts=[cut],t=time.time()-.08))
        if not c.alive: print('connection lost at',i,flush=True); break
        if len(log)%50==0: print(len(log),'of',len(L),flush=True)
    time.sleep(.6)          # keep filming a moment, so the last spot isn't lost at the very end
    c('fps_max 240; firstperson; -duck; r_drawviewmodel 1; cam_snapto 0; cam_collision 1; cam_idealpitch 0; cam_idealyaw 0; cam_idealdist 150'); time.sleep(.3)
    cs2.stop(p); json.dump(log,open(f'data/capture/{TAG}_log.json','w')); print(m,'recorded',len(log),KIND,'pictures')
def cut(out):
    import anchor
    log=json.load(open(f'data/capture/{TAG}_log.json')); T0=f'data/capture/{TAG}_t0.json'
    if not os.path.exists(T0):
        t,sure=anchor.ends(TAG) if TAG.endswith('_props') else anchor.byclock(TAG) if len(log)<15 else anchor.anchor(TAG); assert sure>(.6 if TAG.endswith('_props') else .3),'the film does not clearly match its log'; json.dump(t,open(T0,'w'))
    t0=json.load(open(T0)); src=f'data/capture/{TAG}.mkv'; os.makedirs(f'{out}/img/{m}',exist_ok=True)
    made=max(os.path.getmtime(f'data/capture/{TAG}_log.json'),os.path.getmtime(T0))
    def one(e):
        f=f"{out}/img/{m}/{e['id']}-{KIND}.webp"
        if os.path.exists(f) and os.path.getmtime(f)>made and not (ids and e['id'] in ids.split(',')): return os.path.getsize(f)
        for back in(0,.1,.25):          # the last spot can sit right at the end of the film
            raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-ss',f"{e['t']-t0-back:.3f}",'-i',src,'-frames:v','1','-vf','scale=1280:720:flags=lanczos','-f','image2pipe','-c:v','png','-'],capture_output=True).stdout
            if raw: break
        else: print('FAILED',e['id'],flush=True); return 0
        Image.open(io.BytesIO(raw)).convert('RGB').save(f+'.tmp','WEBP',quality=66,method=6); os.replace(f+'.tmp',f); return os.path.getsize(f)
    with ThreadPoolExecutor(int(os.environ.get('W',3))) as ex: S=list(ex.map(one,log))
    print(m,KIND,sum(x>0 for x in S),'of',len(log),'pictures, KB avg %.0f'%(sum(S)/len(S)/1024))
if __name__=='__main__' and len(sys.argv)<3:
    while os.path.exists('data/capture/PAUSE'): time.sleep(2)          # another chat has the game: wait here, between maps
if __name__=='__main__': cut(sys.argv[3]) if len(sys.argv)>2 else film()
