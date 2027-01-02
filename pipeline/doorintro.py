"""The short opening shot for lineups that only land with a door open (or glass broken): the door from the thrower's side, shut, then opening. doorcut.py puts it in front of the clip.
Usage (from F:/cs2-data): python -u code/doorintro.py <map> [ids,comma]   ->  data/capture/<map>_doorintro.mkv and _log.json
Needs doorcheck.py (which state each one needs) and doorfind.py (which door)."""
import sys; sys.path.insert(0,'code')
import json,math,os,time
def needs(s,t):
    """what has to be done first, from doorcheck.py's throws in every state: None, 'shut', 'open', 'away' or 'toward'. Ones that land in an odd mix of states just bounce unluckily now and then, so they say nothing"""
    lim=60 if t in('smoke','molotov') else 100; ok={k:d is not None and d<=lim for k,d in s.items()}; op=[k for k in('open','away','toward') if ok.get(k)]
    if ok.get('shut'): return 'shut' if len(s)>2 and not op and not ok.get('gone') else None
    if 'toward' not in s: return 'open' if op else None          # only tried shut and open
    if not ok.get('gone',True) or not op: return None          # lands in one odd state only, or never
    return 'toward' if not ok.get('away') else 'open' if ok.get('open') and ok.get('toward') else 'away'          # 'open' swings whichever way the map likes, so if it or 'toward' misses while 'away' lands, the way it swings matters
def view(l,near):
    """eye and angles for looking at the door from the thrower's side, where the grenade comes from"""
    import numpy as np
    k,_,o,yaw=near; p=np.array(l['path'],float).reshape(-1,3); P=np.concatenate([a+(b-a)*np.linspace(0,1,max(2,int(np.linalg.norm(b-a)/8)))[:,None] for a,b in zip(p,p[1:])]); a=math.radians(yaw)
    C=[np.array([o[0]-math.sin(a)*s*28,o[1]+math.cos(a)*s*28]) for s in(1,-1)] if k.startswith('prop_door') else [np.array(o[:2])]
    c=min(C,key=lambda c:np.hypot(*(P[:,:2]-c).T).min()); d=np.hypot(*(P[:,:2]-c).T); hit=int(d.argmin()); z=o[2]+(50 if k.startswith('prop_door') else 0)
    far=[i for i in range(hit) if d[i]>=150]; e=P[far[-1]] if far else np.array(l['stand']); eye=[float(e[0]),float(e[1]),o[2]+66 if k.startswith('prop_door') else float(e[2])]
    if abs(o[0]-257)<1 and abs(o[1]+1310)<1 and eye[0]>257: eye[:2]=[396.,-1350.]          # Nuke: further along the wall there is a wall in the way
    dx,dy,dz=c[0]-eye[0],c[1]-eye[1],z-eye[2]; return eye,-math.degrees(math.atan2(dz,math.hypot(dx,dy))),math.degrees(math.atan2(dy,dx))
def lob(eye,c):
    """pitch to look at so that a full throw flies through the point c: a grenade leaves about ten degrees above the crosshair, at 675 units a second, and falls at 320"""
    d=math.hypot(c[0]-eye[0],c[1]-eye[1]); up=c[2]-eye[2]; best=None
    for k in range(-600,601):
        p=k/10; a=math.radians(-(p-(90-abs(p))/9)); t=d/(675*math.cos(a)); e=abs(675*math.sin(a)*t-160*t*t-up)
        if best is None or e<best[0]: best=(e,p)
    return best[1]
if __name__=='__main__':
    import cs2,capture as C
    m=sys.argv[1]; T={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']}; S=json.load(open('data/capture/doorstate.json')); N=json.load(open('data/capture/doornear.json')); W={i:needs(s,T[i]['type']) for i,s in S.items() if i in T and i in N}; W={i:w for i,w in W.items() if w}; ids=[i for i in sys.argv[2].split(',') if i in W] if len(sys.argv)>2 else list(W); tag=os.environ.get('TAG') or m+'_doorintro'; c=cs2.attach(); log=[]
    C.load(c,m,'t'); C.noclip(c,True); c('r_drawviewmodel 0; god 1'); q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
    for i in ids:
        eye,pi,ya=view(T[i],N[i]); glass=not N[i][0].startswith('prop_door')
        if glass: c('mp_restartgame 1'); time.sleep(3.5); C.noclip(c,True); c('r_drawviewmodel 0; give weapon_decoy; use weapon_decoy'); time.sleep(1.2); pi=lob(eye,[eye[0]+math.cos(math.radians(ya))*math.dist(eye[:2],N[i][2][:2]),eye[1]+math.sin(math.radians(ya))*math.dist(eye[:2],N[i][2][:2]),N[i][2][2]])          # only a grenade breaks these panes, so one is thrown through it
        else: c('ent_fire prop_door_rotating Close'); time.sleep(1.4)
        C.place(c,[eye[0],eye[1],eye[2]-64],pi,ya); cut=time.time(); time.sleep(.45); c('+attack') if glass else None; time.sleep(.45); go=time.time()
        skip=None
        if glass and W[i]!='shut': c('-attack')
        elif W[i]=='toward':          # a door opens away from whoever is named: step through it for a moment, then come back. doorcut.py leaves that moment out
            o,yw=N[i][2],math.radians(N[i][3]); mid=(o[0]-math.sin(yw)*28,o[1]+math.cos(yw)*28); far=[2*mid[0]-eye[0],2*mid[1]-eye[1]]
            c(f'setpos {far[0]:.1f} {far[1]:.1f} {eye[2]-64:.1f}'); time.sleep(.1); c('ent_fire prop_door_rotating OpenAwayFrom !player'); time.sleep(.06); c(f'setpos {eye[0]:.1f} {eye[1]:.1f} {eye[2]-64:.1f}; setang {pi:.3f} {ya:.3f} 0'); skip=[go-.03,time.time()+.09]
        elif W[i]!='shut': c('ent_fire prop_door_rotating OpenAwayFrom !player')
        time.sleep(1.9); log.append(dict(id=i,cuts=[cut],go=go,skip=skip,end=time.time(),need=W[i],glass=glass)); print(time.strftime('%X'),i,W[i],[round(x) for x in eye],round(pi),round(ya),flush=True)
    time.sleep(.5); C.noclip(c,False); c('r_drawviewmodel 1'); cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(m,'recorded',len(log),'door shots')
