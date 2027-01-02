"""The short opening shot for lineups that only land with a door open (or glass broken): the door from the thrower's side, shut, then opening. doorcut.py puts it in front of the clip.
Usage (from F:/cs2-data): python -u code/doorintro.py <map> [ids,comma]   ->  data/capture/<map>_doorintro.mkv and _log.json
Needs doorcheck.py (which state each one needs) and doorfind.py (which door)."""
import sys; sys.path.insert(0,'code')
import json,math,os,time
def needs(s,t):
    """what has to be done first, from doorcheck.py's throws in every state: None, 'shut', 'open', 'away' or 'toward'. Ones that land in an odd mix of states just bounce unluckily now and then, so they say nothing"""
    lim=60 if t in('smoke','molotov') else 100; good={k for k,d in s.items() if d is not None and d<=lim}; op=good-{'shut'}
    if 'toward' not in s: return None if 'shut' in good or not op else 'open'          # only tried shut and open
    if 'shut' in good: return 'shut' if not op else None
    return 'open' if {'away','toward'}<=op else 'away' if {'away','gone'}<=op else 'toward' if {'toward','gone'}<=op else None
def view(l,near):
    """eye and angles for looking at the door from the thrower's side, where the grenade comes from"""
    import numpy as np
    k,_,o,yaw=near; p=np.array(l['path'],float).reshape(-1,3); P=np.concatenate([a+(b-a)*np.linspace(0,1,max(2,int(np.linalg.norm(b-a)/8)))[:,None] for a,b in zip(p,p[1:])]); a=math.radians(yaw)
    C=[np.array([o[0]-math.sin(a)*s*28,o[1]+math.cos(a)*s*28]) for s in(1,-1)] if k.startswith('prop_door') else [np.array(o[:2])]
    c=min(C,key=lambda c:np.hypot(*(P[:,:2]-c).T).min()); d=np.hypot(*(P[:,:2]-c).T); hit=int(d.argmin()); z=o[2]+(50 if k.startswith('prop_door') else 0)
    far=[i for i in range(hit) if d[i]>=150]; e=P[far[-1]] if far else np.array(l['stand']); eye=[float(e[0]),float(e[1]),o[2]+66 if k.startswith('prop_door') else float(e[2])]
    if abs(o[0]-257)<1 and abs(o[1]+1310)<1 and eye[0]>257: eye[:2]=[396.,-1350.]          # Nuke: further along the wall there is a wall in the way
    dx,dy,dz=c[0]-eye[0],c[1]-eye[1],z-eye[2]; return eye,-math.degrees(math.atan2(dz,math.hypot(dx,dy))),math.degrees(math.atan2(dy,dx))
if __name__=='__main__':
    import cs2,capture as C
    m=sys.argv[1]; T={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']}; S=json.load(open('data/capture/doorstate.json')); N=json.load(open('data/capture/doornear.json')); W={i:needs(s,T[i]['type']) for i,s in S.items() if i in T and i in N}; W={i:w for i,w in W.items() if w}; ids=sys.argv[2].split(',') if len(sys.argv)>2 else list(W); tag=os.environ.get('TAG') or m+'_doorintro'; c=cs2.attach(); log=[]
    C.load(c,m,'t'); C.noclip(c,True); c('r_drawviewmodel 0; god 1'); q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
    for i in ids:
        eye,pi,ya=view(T[i],N[i]); glass=not N[i][0].startswith('prop_door')
        if glass: c('mp_restartgame 1'); time.sleep(3.5); C.noclip(c,True); c('r_drawviewmodel 0')
        else: c('ent_fire prop_door_rotating Close'); time.sleep(1.4)
        C.place(c,[eye[0],eye[1],eye[2]-64],pi,ya); cut=time.time(); time.sleep(.9); go=time.time()
        if W[i]!='shut': c('ent_fire func_breakable Break' if glass else 'ent_fire prop_door_rotating '+('Open' if W[i]=='toward' else 'OpenAwayFrom !player'))
        time.sleep(1.9); log.append(dict(id=i,cuts=[cut],go=go,end=time.time(),need=W[i],glass=glass)); print(time.strftime('%X'),i,W[i],[round(x) for x in eye],round(pi),round(ya),flush=True)
    time.sleep(.5); C.noclip(c,False); c('r_drawviewmodel 1'); cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(m,'recorded',len(log),'door shots')
