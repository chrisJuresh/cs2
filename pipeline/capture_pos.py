"""Record each position: the pro's real movement up to the first enemy with a bot walking the enemy's real path, then a third-person picture of the spot.
Usage (from F:/cs2-data): python code/capture_pos.py <map> [side:n,...]  ->  data/capture/pos_<map>.mkv, pos_<map>_log.json"""
import sys; sys.path.insert(0,'code')
import json, time, re, os, cs2, capture as K
import numpy as np
from scipy.interpolate import PchipInterpolator
m=sys.argv[1]; want=set(sys.argv[2].split(',')) if len(sys.argv)>2 else None
P={k.split('|')[1]:v for k,v in json.load(open('data/capture/paths.json')).items() if k.startswith(m+'|')}; P={k:v for k,v in P.items() if '@' not in k}; tag=f'pos_{m}'
if os.environ.get('REDO'):                                                       # spoiled by a pop-up: same example again; enemy hidden: other real examples
    A=json.load(open('data/capture/paths.json')); P={f'{i}@{k}':A[f'{m}|{i}'+(f'@{k}' if k else '')] for i,why in json.load(open(f'data/capture/pos_{m}_redo.json')) for k in((0,1) if why=='pop-up' else (1,2,3)) if f'{m}|{i}'+(f'@{k}' if k else '') in A}; tag+='_retake'
if K.OPEN:                                                                       # still hidden behind a door that starts shut: every real example again, with the doors open
    A=json.load(open('data/capture/paths.json')); P={f'{i}@{k}':A[f'{m}|{i}'+(f'@{k}' if k else '')] for i in os.environ['OPEN'].split(',') for k in range(6) if f'{m}|{i}'+(f'@{k}' if k else '') in A}; tag=f'pos_{m}_open_retake'
if os.environ.get('EXTRA'):                                                      # the spots that only matter on another buy, numbered from 100: three real examples each, the first that shows the enemy wins
    A=json.load(open('data/capture/paths.json')); P={f'{i}@{k}':A[f'{m}|{i}'+(f'@{k}' if k else '')] for i in {q.split('|')[1].split('@')[0] for q in A if q.startswith(m+'|')} if int(i.split('-')[2])>=100 for k in [k for k in range(20) if f'{m}|{i}'+(f'@{k}' if k else '') in A][:3]}; tag=f'pos_{m}_extra_retake'
if os.environ.get('TAKES'):                                                     # chosen real examples by name, pos-t-8@3,pos-t-8@4: the one on the site glitches
    A=json.load(open('data/capture/paths.json')); P={k:A[f'{m}|{k[:-2] if k.endswith("@0") else k}'] for k in os.environ['TAKES'].split(',')}; tag=f'pos_{m}_takes_retake'
import props,run; PROPS=props.wanted(m)
if PROPS:                                                                         # the spots that usually have a smoke or fire in view, again with it there: a few real examples each
    P={k.split('|')[1]:v for k,v in json.load(open('data/capture/paths_smoke.json')).items() if k.startswith(m+'|')}; tag=f'pos_{m}_smoke_retake'          # smoke_examples.py: real rounds that had it up and the enemy in view
if os.environ.get('PEEK'):                                                      # the usual peek with the usual gun, chosen by peeks.py: PEEK=1 films the best example of each, PEEK=ids the ones named, like pos-ct-3@81
    A={k.split('|')[1]:v for k,v in json.load(open('data/capture/paths_peek.json')).items() if k.startswith(m+'|')}; P={k:v for k,v in A.items() if k.endswith('@80')} if os.environ['PEEK']=='1' else {k:A[k] for k in os.environ['PEEK'].split(',') if k in A}; tag=f'pos_{m}_peek_retake'; PROPS=True
LATE=float(os.environ.get('LATE',0)); tag+=os.environ.get('SUFFIX','')                     # the enemy was still behind a crest or corner at first contact: put the enemy this many seconds further on, with the view as it was
CAM=json.load(open(f'data/capture/{m}_'+('peekcams' if os.environ.get('PEEK') else 'standcams')+'.json')); CAM.update({k+'@0':v for k,v in CAM.items() if '@' not in k}); c=cs2.attach(); log=[]; side=None; rec=None
def track(a):
    a=np.array(a,float); a[:,4]=np.degrees(np.unwrap(np.radians(a[:,4]))); t=np.arange(len(a))/8
    for i in range(1,len(a)): 
        if np.hypot(*(a[i,:2]-a[i-1,:2]))<.6: a[i,:2]=a[i-1,:2]
    f=PchipInterpolator(t,a); return lambda x:f(min(max(x,0),t[-1])),t[-1]
def bots():
    """entity numbers of the two bots: the enemy, and a friend who stands in for you in the third-person picture"""
    out={}
    for l in c.ask('ent_find cs_player_controller',wait=.4)+c.ask('ent_find player',wait=.4): 
        q=re.search(r"'player' : '([^']*)' \(entindex (\d+)\)",l)
        if q: out[int(q[2])]=q[1]
    return sorted(out)
def put(i,x,y,z): return '; '.join(f'ent_setpos {k} {x:.1f} {y:.1f} {z:.1f}' for k in i)      # the game lists a bot as two entities
GUN=lambda v,sd:'weapon_awp' if v.get('gun')=='awp' else 'weapon_m4a1_silencer' if sd=='ct' else 'weapon_ak47'
for key in sorted(P,key=lambda k:(k.split('-')[1],P[k].get('gun','')!='rifle',k)):
    _,sd,n=key.split('@')[0].split('-'); v=P[key]; kit=(sd,GUN(v,sd))
    if want and f'{sd}:{n}' not in want: continue
    if kit!=side:
        c('bot_kick'); (K.load(c,m,sd) if side is None and not os.environ.get('NOLOAD') else K.team(c,sd)); side=kit; c(f'mp_{sd}_default_primary {kit[1]}'); foe='t' if sd=='ct' else 'ct'          # the friend in the third-person picture gets the same gun
        base=set(bots()); c('bot_quota_mode normal','bot_stop 1','bot_dont_shoot 1','bot_join_after_player 0',f'bot_add_{foe}'); time.sleep(1.2); e=[x for x in bots() if x not in base]; c(f'bot_add_{sd}'); time.sleep(1.2); a=[x for x in bots() if x not in base and x not in e]; print(sd,kit[1],'enemy',e,'friend',a,flush=True); E,F=e,a; c('mp_restartgame 1'); time.sleep(9); c(*[x for x in K.SETUP if not x.startswith('bot_')]); c('bot_stop 1','r_drawviewmodel 1')
        if PROPS: K.arm(c,sd)
        c('give '+kit[1]); time.sleep(1.2); c('slot1')
        if rec is None: rec=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
    if K.OPEN: K.openup(c)
    A,ta=track(v['me']); B,tb=track(v['foe']); K.noclip(c,True); p=A(0); q=B(0); cuts=[]; far=(0,0,3000)
    full=props.drop(c,v.get('props') if PROPS else None,True); c('r_drawviewmodel 1; slot1',put(F,*far)); K.place(c,p[:3],p[3],p[4]); cuts.append(time.time()); c(put(E,*q[:3])); time.sleep(.6); props.wait(full); t0=time.time(); con=v['contact']/8
    # One picture at a time: move, wait until the game has taken the move and drawn it, go on. However busy the PC is, no step is late or lost; poses.py puts them together at 30 a second.
    # The enemy's legs move because the bot really runs: it copies the keys pressed here, turned to its own way of facing, while the player (no speed in noclip) stays put.
    # Putting a bot somewhere restarts its stride, so that stops a moment before it comes into view; from there run.py steers it along the pro's path. The game runs slowly enough for one step to last one picture.
    first=max(0,con-3.2); hold=.12; pose=[]; held=set(); c('sv_noclipspeed 0; bot_stop 0; bot_mimic 1; host_timescale .26'); R=run.Runner(B,tb); free=con-float(os.environ.get('FREE',.8)); was=None
    for k in range(int((ta-first)*30)+1):
        t=first+k/30; p=A(t); q=B(t); now=time.time(); dt=min(.08,(now-was)*.26) if was else 1/30; was=now; loose=t>free and not R.jumps(t); w=R.keys(t,dt,loose); keys=''.join(f'-{x}; ' for x in held-w)+''.join(f'+{x}; ' for x in w-held); held=w
        pose.append(c.ack(f'{keys}bot_mimic_yaw_offset {(q[4]-p[4])%360:.1f}; setpos {p[0]:.2f} {p[1]:.2f} {p[2]:.2f}; setang {p[3]:.2f} {p[4]:.2f} 0'+('' if loose else '; '+put(E,q[0],q[1],q[2]+2)),f'PZ{k}Z')); time.sleep(.9 if k==0 else hold)
        if k==0: was=None
    if os.environ.get('WHERE'): print('meant to be at',np.round(q[:3]),'model',np.round(R.x),c.ask(f'ent_dump {E[0]}',wait=1.2)[:60],c.ask(f'ent_dump {E[-1]}',wait=1.2)[:90],flush=True)
    c('-forward; -back; -left; -right; -sprint; bot_mimic 0; bot_stop 1; host_timescale 1; sv_noclipspeed 1200')
    e1=dict(id=key,start=t0,contact=pose[min(len(pose)-1,int((con-first)*30))],end=time.time(),cuts=cuts,late=LATE,pose=pose); p=A(con); q=B(con+LATE); c(f'setpos {p[0]:.2f} {p[1]:.2f} {p[2]:.2f}; setang {p[3]:.2f} {p[4]:.2f} 0'); c(put(E,*q[:3])); time.sleep(.8); e1['still']=time.time(); time.sleep(.3); c(put(E,*far)); time.sleep(.3); e1['empty']=time.time(); time.sleep(.25)      # the same view without the enemy, to tell whether they can be seen
    if key in CAM:
        g=CAM[key]; c(f'bot_stop 0; bot_mimic 1; bot_mimic_yaw_offset {(p[4]-g[4])%360:.1f}')      # the stand-in copies the camera's angles, turned to face the way the pro looked
        c('r_drawviewmodel 0',put(F,p[0],p[1],p[2]),f'setpos {g[0]} {g[1]} {g[2]-64:.1f}; setang {g[3]} {g[4]} 0'); cuts.append(time.time()); time.sleep(1.1); c(put(F,p[0],p[1],p[2])); time.sleep(.3); e1['stand']=time.time(); time.sleep(.3); c('bot_mimic 0; bot_stop 1')
    c('ent_remove_all smokegrenade_projectile; ent_remove_all inferno'); K.noclip(c,False); log.append(e1); print(key,round(ta,1),'ok',flush=True); json.dump(log,open(f'data/capture/{tag}_log.json','w'))
if rec: cs2.stop(rec)
c('bot_kick'); print(m,'positions recorded',len(log))
