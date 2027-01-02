"""Throw every lineup of a map in the real game and record it in one long take, with a time log for cutting.
Usage (from F:/cs2-data): python code/capture.py <map> [first] [count]   ->  data/capture/<map>.mkv, <map>_log.json"""
from lift import settle
import sys; sys.path.insert(0,'code')
import props
import json, time, math, os, re
import cs2
SLOT=dict(he='slot6',flash='slot7',smoke='slot8',molotov='slot10')
SETUP=['sv_cheats 1','mp_give_player_c4 0','log on','sv_logecho 1','mp_logdetail 3','bot_kick','bot_quota 0','mp_limitteams 0','mp_autoteambalance 0','mp_ignore_round_win_conditions 1','mp_freezetime 0','mp_roundtime 60','mp_roundtime_defuse 60','mp_warmup_end','sv_infinite_ammo 1','ammo_grenade_limit_total 5','mp_buy_anywhere 1','mp_solid_teammates 0',
 'cl_drawhud 0','r_show_build_info 0','cl_hud_telemetry_frametime_show 0','cl_hud_telemetry_ping_show 0','cl_hud_telemetry_net_misdelivery_show 0','cl_hud_telemetry_net_detailed 0','cl_hud_telemetry_serverrecvmargin_graph_show 0','r_drawtracers_firstperson 0','cl_showfps 0','sv_grenade_trajectory_prac_pipreview 0','sv_grenade_trajectory_prac_trailtime 0','fps_max 240','engine_no_focus_sleep 0','cl_bob_lower_amt 0','snd_mute_losefocus 1','volume 0','god 1','sv_falldamage_scale 0','mp_respawn_on_death_t 1','mp_respawn_on_death_ct 1','cl_teamid_overhead_mode 0']
def noclip(c,on):
    """noclip only toggles, so read the game's reply and press again if it went the wrong way"""
    for _ in range(2):
        if any(re.search('noclip '+('on' if on else 'off'),l,re.I) for l in c.ask('noclip',pat='noclip (on|off)',limit=1)): return True
    return False
def spare():
    """GB Windows can still hand out, and GB of free RAM"""
    import ctypes as C
    class M(C.Structure): _fields_=[('n',C.c_ulong),('load',C.c_ulong)]+[(k,C.c_ulonglong) for k in('tp','ap','tc','ac','tv','av','x')]
    m=M(); m.n=C.sizeof(M); C.windll.kernel32.GlobalMemoryStatusEx(C.byref(m)); return m.ac/2**30,m.ap/2**30
def load(c,m,side):
    for k in range(120):                                                              # a map load with no memory left would take the game down: wait for room, at most 20 minutes
        a,r=spare()
        if a>=4 and r>=2: break
        if k%6==0: print(time.strftime('%X'),'waiting for memory: %.1f GB left to hand out, %.1f GB RAM free'%(a,r),flush=True)
        time.sleep(10)
    c('game_type 0; game_mode 1; map de_'+m); t=time.time(); time.sleep(6)
    while time.time()-t<120:
        o=c.ask('status',pat='#end',limit=2)
        if any(f'[1: de_{m} |' in l for l in o) and any('Client:' in l and 'Connected' in l for l in o): break
        time.sleep(1)
    else: raise SystemExit('map did not load')
    time.sleep(3); team(c,side); print(m,'ready in %.0fs'%(time.time()-t),flush=True)
def arm(c,side): c('; '.join('give '+w for w in ('weapon_smokegrenade','weapon_flashbang','weapon_hegrenade','weapon_incgrenade' if side=='ct' else 'weapon_molotov'))); time.sleep(1.2)
def openup(c):
    """doors open, glass and vents broken: a round starts with them shut, but pros have usually been through"""
    c('ent_fire prop_door_rotating Open; ent_fire func_breakable Break; ent_fire prop_door_rotating_breakable Open')
MOVED=False
def swing(c,l,state):
    """put doors and glass in one state before a throw: shut, open (their own way), away from the thrower, toward the thrower, or gone (broken or taken out)"""
    global MOVED
    if state=='shut':
        if MOVED: c('ent_fire prop_door_rotating Close'); time.sleep(1.3); MOVED=False          # left open by the throw before; glass stays broken until the map loads again
        return
    MOVED=True
    c('ent_fire func_breakable Break')
    if state=='gone': c('ent_remove_all prop_door_rotating'); time.sleep(.2); return
    if state=='open': return openup(c)
    c('ent_fire prop_door_rotating Close'); time.sleep(1.3); at=spot(c,l['stand'])
    if state=='toward' and at: far=[float(x) for x in os.environ['FAR'].split(',')] if os.environ.get('FAR') else l['path'][len(l['path'])//6*3:][:3]; at=spot(c,[far[0],far[1],far[2]-40],True) or at      # stand on the far side, so the door swings back at the thrower
    if at: place(c,at,l['pitch'],l['yaw']); time.sleep(.2)
    c('ent_fire prop_door_rotating OpenAwayFrom !player'); time.sleep(1.1)
def team(c,side):
    c(*SETUP); c(f'jointeam {2 if side=="t" else 3} 1'); time.sleep(3.2); c(*SETUP); c('mp_restartgame 1'); time.sleep(9); c(*SETUP); time.sleep(.3)   # long enough for the match start titles to go
    arm(c,side); props.SIDE=side; c('god 1')   # sv_infinite_ammo keeps them until you die, and a fire dropped for the scene must not kill
    if OPEN: openup(c); time.sleep(1.5)
TURN=os.environ.get('TURN')           # old way: run in the pro's exact direction and turn onto the mark at the throw. Default: hold the crosshair on the mark for the whole run, as the site says to
DOORS=os.environ.get('DOORS')         # shut, open, away, toward or gone: later passes, over the ids in BAD
OPEN=bool(os.environ.get('OPEN'))   # third pass, with everything open: reads misses2.json and tries the pros' most common throw plus one other
NUDGE=[(0,0)]+[(r*math.cos(a*math.pi/4),r*math.sin(a*math.pi/4)) for r in (.1,.3,.6,1,1.5,2,3,4,6) for a in range(8)]
def spot(c,s,quick=False):
    """feet position the game accepts: pros press against walls, and rounding can land inside one"""
    for dz in(1,8,16,28,40) if quick else (1,3,8,16):
        for dx,dy in NUDGE[:1]+NUDGE[33:41:2] if quick else NUDGE:
            if not any('into world' in l for l in c.ask(f'setpos {s[0]+dx:.2f} {s[1]+dy:.2f} {s[2]+dz:.2f}; echo OBMARK',pat='OBMARK',limit=1)): return [round(s[0]+dx,2),round(s[1]+dy,2),round(s[2]+dz,2)]
def place(c,s,p,y): c(f'setpos {s[0]:.2f} {s[1]:.2f} {s[2]:.2f}; setang {p:.3f} {y:.3f} 0')   # feet height
def lines(c,since,pat,limit):
    """first server log line matching pat after a moment, and when it arrived"""
    end=time.time()+limit; rx=re.compile(pat)
    while True:
        for t,x in list(c.buf)[-400:]:
            if t>=since:
                m=rx.search(x)
                if m: return t,m
        if time.time()>end: return None,None
        time.sleep(.004)
N=r' (-?[\d.]+)'
def interp(x,X,Y):
    if x<=X[0]: return Y[0]
    for i in range(1,len(X)):
        if x<=X[i]: return Y[i-1]+(Y[i]-Y[i-1])*(x-X[i-1])/(X[i]-X[i-1])
    return Y[-1]
def run_speed(l,V,u):
    """the player's own speed, from the grenade's: throw velocity is aim x power + 1.25 x player velocity"""
    a=math.radians(l['pitch']-(90-abs(l['pitch']))/9); b=math.radians(l['yaw']); s=675*(.7*{'left':1,'both':.5,'right':0}[l['btn']]+.3)
    return ((V[0]-math.cos(a)*math.cos(b)*s)*u[0]+(V[1]-math.cos(a)*math.sin(b)*s)*u[1])/1.25
def heading(yaw,keys):
    """the way these keys move you while you look along yaw"""
    a=math.radians(yaw); f=('forward' in keys)-('back' in keys); s=('left' in keys)-('right' in keys); x=f*math.cos(a)-s*math.sin(a); y=f*math.sin(a)+s*math.cos(a); n=math.hypot(x,y) or 1; return [x/n,y/n]
PROPS={}          # lineup -> smokes and fires to have up (props.py), when PROPS=1
def throw(c,l,cam,log,run=None,want=None,again=False):
    """Aim picture from the exact release spot, then (for moving throws) the real run-in, the throw, and the landing camera.
    The game logs each grenade's release point and speed. A take that leaves the pro's release point is dropped, corrected and thrown again."""
    l,run,want=settle(l,run,want)
    run0=run; cuts=[]; go=lambda s,p,y: (place(c,s,p,y),cuts.append(time.time()))
    c('-attack; -attack2; -jump; -duck; -forward; -back; -left; -right; -sprint; r_drawviewmodel 1; ent_remove_all smokegrenade_projectile; ent_remove_all inferno; ent_remove_all molotov_projectile'); full=props.drop(c,PROPS.get(l['id'])); at=spot(c,l['stand'])
    if not at: log.append(dict(id=l['id'],stuck=True)); return
    c(SLOT[l['type']]); go(at,l['pitch'],l['yaw']); e=dict(id=l['id'],spot=at,cuts=cuts,how=dict(move=l['move'],jump=l['jump'],dir=l['dir'],air=bool(l.get('air'))))
    if PROPS.get(l['id']): e['props']=len(PROPS[l['id']])
    if l['crouch']: c('+duck')
    time.sleep(.85); props.wait(full); c(f"setang {l['pitch']:.3f} {l['yaw']:.3f} 0"); e['aim']=time.time(); time.sleep(.45)
    B={'left':['attack'],'right':['attack2'],'both':['attack','attack2']}[l['btn']]; rel='; '.join('-'+b for b in B); start=None
    walk=l['move']=='walk'; P=[want[k] for k in('x0','y0','z0')]
    air=run['keys'].split('-') if run and l['move']=='stand' else []
    if air: run=None
    if run:
        K=run['keys'].split('-'); u=run['dir'] if TURN else heading(l['yaw'],K); sp=run['speed']; T=interp(sp,[0,65,95,115,123],[0,.2,.35,.5,.62]) if walk else interp(sp,[0,120,183,227,245],[0,.2,.41,.56,.71])   # how long to run, from rest, to reach the pro's speed
        far=lambda T: interp(T,[0,.2,.41,.56,.71],[0,14,72,105,139])*(.55 if walk else 1)
        def begin(T,shift):
            for t in [T]+[x for x in(.5,.4,.3,.2) if x<T-.05]:
                q=[at[0]-u[0]*far(t)+shift[0],at[1]-u[1]*far(t)+shift[1],at[2]]; r=spot(c,q,True)
                if not r or math.dist(r[:2],q[:2])>7: continue
                time.sleep(.3); g=[re.search('setpos'+N*3,x) for x in c.ask('getpos',pat='setpos -?\\d+\\.\\d{4}',limit=.5)]; g=[x for x in g if x]
                if g and abs(float(g[-1][3])-64-r[2])<26: return r,t         # still on solid ground, not falling under the map
            return None,T
        shift=[x*sp*.2 if l['jump'] else 0 for x in u]; sd=l.get('seed')
        if sd: shift=[sd[0][i]-at[i]+u[i]*far(sd[1]) for i in(0,1)]; start,T=sd          # the run that worked last time
        else: start,T=begin(T,shift)          # a jump throw leaves the hand later, further along the run
    snap=l['jump'] and 5<=want['airticks']<=17      # the game gives every normal jump throw the same height, whatever the exact timing
    hold=(.05 if snap else max(-.12,min(.25,(want['airticks']-14)/64))) if l['jump'] else 0; tries=[]; best=None; capped=False; T,shift=(T,shift) if run else (0,[0,0]); N_=6 if start or l['jump'] else 3
    if walk and start: c('+sprint')
    for k in range(N_):
        if k:
            c(f"{SLOT[l['type']]}; ent_remove_all smokegrenade_projectile; ent_remove_all molotov_projectile; ent_remove_all inferno; ent_remove_all flashbang_projectile; ent_remove_all hegrenade_projectile")
            if PROPS.get(l['id']): full=props.drop(c,PROPS[l['id']]); c(SLOT[l['type']])
            place(c,start or at,l['pitch'],l['yaw']); time.sleep(.6); props.wait(full)          # a teleport keeps your speed, so stop first
        if k or start: go(start or at,l['pitch'],run['yaw'] if start and TURN else l['yaw']); time.sleep(.35)
        c('; '.join('+'+b for b in B)); time.sleep(.42); up=time.time()
        if start: c('; '.join('+'+x for x in K)); e['run']=up; up+=max(.02,T-.11)
        aim=f"setang {l['pitch']:.3f} {l['yaw']:.3f} 0"
        if not l['jump']: time.sleep(max(0,up-time.time())); e['rel']=c(f'{aim}; {rel}')
        elif hold>=0: time.sleep(max(0,up-hold-time.time())); c('; '.join('+'+x for x in ['jump']+air)); time.sleep(hold); e['rel']=c(f'{aim}; {rel}')
        else: time.sleep(max(0,up-time.time())); e['rel']=c(f'{aim}; {rel}'); time.sleep(-hold); c('+jump')
        when,m=lines(c,e['rel'],r'sv_throw_\w+'+N*9,.7)
        if start or l['jump']: time.sleep(.04); c('; '.join('-'+x for x in (K if start else [])+['jump']+air))
        if not m:                                                                   # nothing left the hand: the player died and came back without grenades
            c('; '.join('-'+b for b in B)+'; -sprint; -duck'); arm(c,l['side']); print('no throw seen, grenades handed out again',l['id'],flush=True)
            if not k and not again: return throw(c,l,cam,log,run0,want,True)        # start over, so the aim picture shows the grenade too
            tries.append(None); continue
        x=[float(m[i]) for i in range(1,10)]; V=x[6:]; E=[x[i]+V[i]/64-P[i] for i in range(3)]; E[2]*=not snap; big=math.hypot(*E); ds=sp-run_speed(l,V,u) if start else 0; tries.append([round(q,1) for q in E]+[round(ds)])
        stuckspeed=len(tries)>1 and tries[-2] and abs(tries[-2][3]-round(ds))<4       # a wall behind limits the run: no point trying for more
        if big<=(8 if l.get('loose') else 4) and (abs(ds)<(60 if l.get('loose') else 8 if l['fly']>3 else 18) or stuckspeed or capped): break          # loose: a run that is known to land, so do not tune it away
        if k==N_-1: break
        score=abs(E[2])*1.5+abs(ds)/4*(1 if start else 0)+(0 if start else math.hypot(*E[:2])/2); now=(score,hold,T,E,list(shift),start)
        if best is None or score<best[0]: best=now
        if k==N_-2: _,hold,T,E,shift,start=best; ds=0                               # last go: the best timing so far, moved onto the spot
        elif l['jump'] and not snap and abs(E[2])>4: hold=max(-.12,min(.3,hold-max(-.05,min(.05,E[2]/max(120,302-800*max(0,hold+.12)))))) if now is best else (hold+best[1])/2
        if start and now is not best and k<N_-2:                                    # a longer run made it worse (a wall behind): keep the best run and only move the start
            _,_,T,E,shift,start=best; E=[E[0]*.999,E[1],E[2]]; ds=0; capped=True
        if capped: ds=0
        if start:
            T2=max(.12,min(.95,T+ds/(420 if sp<200 else 260))) if abs(ds)>=18 and not stuckspeed else T
            shift=[shift[i]-E[i] for i in(0,1)]; r,T3=begin(T2,shift)
            if r: start,T=r,T3
        elif math.hypot(*E[:2])>2:                                                 # pressed against a wall, or drifting: stand where the grenade leaves from the right point
            shift=[shift[i]-E[i] for i in(0,1)]; r=spot(c,[l['stand'][0]+shift[0],l['stand'][1]+shift[1],l['stand'][2]],True)
            if r: at=r
    if walk: c('-sprint')
    e['tries']=tries; e['start']=start; e['held']=not TURN; e['T']=round(T,3) if start else 0; e['v']=[round(q) for q in V] if m else None; e['spawn']=when or e['rel']+.1; land=e['spawn']+l['fly']; e.pop('_j',None)
    more=[]
    if cam and isinstance(cam[0],list): k=int(os.environ.get('CAM',0)); cam,more=(cam[k%len(cam)],[]) if l['type']=='he' else (cam[0],cam[1:])      # several viewpoints: a blast needs a throw each, smoke and fire can be filmed from all of them
    if l['type']!='flash' and cam:
        time.sleep(max(0,min(e['spawn']+.7,land-.45)-time.time())); c('-duck; r_drawviewmodel 0'); fly=noclip(c,True); go([cam[0],cam[1],cam[2]-64],cam[3],cam[4]); e['cam']=cuts[-1]; time.sleep(max(0,land-time.time()))
    elif l['type']=='flash': time.sleep(max(0,land-.14-time.time())); e['off']=time.time(); c(f"setang 80 {(l['yaw']+180)%360:.1f} 0")
    when,m=lines(c,e['rel'],r'threw \w+ \['+r'(-?\d+) (-?\d+) (-?\d+)\]',max(.5,land+(3 if l['type']=='smoke' else 1)-time.time()))
    if m: e['at']=[int(m[i]) for i in(1,2,3)]; e['land']=when; e['miss']=round(math.dist(e['at'],l['land']))
    else: e['land']=land
    time.sleep(max(0,e['land']+{'smoke':1.7,'molotov':1.7,'he':.6,'flash':.3}[l['type']]-time.time())); e['end']=time.time()
    if 'cam' in e and more:
        e['views']=[]
        for v in more: go([v[0],v[1],v[2]-64],v[3],v[4]); time.sleep(1.45); e['views'].append([cuts[-1],time.time()])
    if 'cam' in e and fly: noclip(c,False)
    log.append(e)
    if os.environ.get('SAY'): print(time.strftime('%X'),l['id'],e.get('miss'),bool(start),tries,flush=True)
if __name__=='__main__':
    while os.path.exists('data/capture/HOLD') and not os.environ.get('TAG'): time.sleep(2)          # a pause between maps, for tests or for another chat that needs the game
    m=sys.argv[1]; PROPS=props.wanted(m); a=int(sys.argv[2]) if len(sys.argv)>2 else 0; n=int(sys.argv[3]) if len(sys.argv)>3 else 9999
    M=json.load(open('data/site3.json'))['de_'+m]; cams=json.load(open(f'data/capture/{m}_cams.json')); cams2=json.load(open(f'data/capture/{m}_cams2.json')) if os.path.exists(f'data/capture/{m}_cams2.json') else {}; cams={**cams,**cams2} if os.environ.get('RESHOOT') else {**cams,**{i:v[0] for i,v in cams2.items() if i not in cams}}; c=cs2.attach()
    L=sorted(M['lineups'],key=lambda l:(l['side'],l['type'],l['id']))[a:a+n]; log=[]; side=None; tag=os.environ.get('TAG') or f'{m}_{a}'
    if os.environ.get('IDS'): want=set(os.environ['IDS'].split(',')); L=[l for l in L if l['id'] in want]
    W=json.load(open('data/capture/release.json'))
    if os.environ.get('RETRY'):                                                  # second pass: the lineups that missed, with up to three other pros' versions of the same throw
        bad=json.load(open(f'data/capture/{os.environ["BAD"]}.json' if os.environ.get('BAD') else 'data/capture/misses2.json' if OPEN else 'data/capture/misses1.json')); ALT=json.load(open('data/capture/alts.json')); tag=os.environ.get('TAG') or f'{m}_retry'+('_'+DOORS if DOORS else '_open' if OPEN else '')+str(a); LIM=dict(smoke=60,molotov=60,flash=100,he=100); L=[l for l in sorted(M['lineups'],key=lambda l:(l['side'],l['type'],l['id'])) if l['id'] in bad][a:a+n]
    if os.environ.get('RESHOOT'):
        best=json.load(open('data/capture/results.json')); ALT=json.load(open('data/capture/alts.json')); LIM=dict(smoke=60,molotov=60,flash=100,he=100)
        ids={i for v in json.load(open(f"data/capture/{os.environ['RESHOOT']}.json")).values() for i in v}; tag=os.environ.get('TAG') or (f"{m}_retry_view{os.environ.get('CAM',0)}" if os.environ['RESHOOT']=='reshoot' else f"{m}_retry_{os.environ['RESHOOT']}"); L=[l for l in sorted(M['lineups'],key=lambda l:(l['side'],l['type'],l['id'])) if l['id'] in ids and (not os.environ.get('IDS') or l['id'] in os.environ['IDS'].split(',')) and best[l['id']]['ok'] and (l['type']=='he' or not os.environ.get('CAM'))]
    SEED={}
    if os.environ.get('RESHOOT') and PROPS:
        for l in L:
            b=best[l['id']]
            if not b['turned']: SEED.update({e['id']:[e['start'],e['T']] for e in json.load(open(f"data/capture/{b['tag']}_log.json")) if e['id']==l['id'] and e.get('miss')==b['miss'] and e.get('start') and e.get('T')})
    for l in L:
        if l['side']!=side:
            if side is None: (team(c,l['side']) if os.environ.get('NOLOAD') else load(c,m,l['side'])); p=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
            else: team(c,l['side'])
            side=l['side']
        try:
            if os.environ.get('RESHOOT'):
                k=best[l['id']].get('alt'); x=dict(rec={},run=W[l['id']]['run'],rel=W[l['id']]) if k is None else ALT[l['id']][k]
                for go2 in range(3):
                    swing(c,dict(l,**x['rec']),best[l['id']]['doors'])
                    n=len(log); throw(c,dict(l,**x['rec'],seed=SEED.get(l['id']) if not go2 else None),cams.get(l['id']),log,x['run'],x['rel'])
                    if len(log)>n: log[-1]['alt']=k; log[-1]['doors']=best[l['id']].get('doors','shut')
                    if len(log)>n and log[-1].get('miss',9999)<=LIM[l['type']]: break
            elif not os.environ.get('RETRY'): throw(c,l,cams.get(l['id']),log,W[l['id']]['run'],W[l['id']])
            else:
                first=[dict(rec={},run=W[l['id']]['run'],rel=W[l['id']])] if OPEN or (DOORS and DOORS!='shut') or bad[l['id']]>=9998 else []        # spoiled rather than off target: same throw again first
                for k,x in enumerate((first+ALT[l['id']])[:int(os.environ['TRIES']) if os.environ.get('TRIES') else 2 if OPEN else None],-len(first)):
                    if DOORS: swing(c,dict(l,**x['rec']),DOORS)
                    elif OPEN: openup(c)
                    n=len(log); throw(c,dict(l,**x['rec']),cams.get(l['id']),log,x['run'],x['rel'])
                    if len(log)>n: log[-1]['alt']=k if k>=0 else None; log[-1]['doors']=DOORS or ('open' if OPEN else 'shut')
                    if len(log)>n and log[-1].get('miss',9999)<=LIM[l['type']]: break
        except Exception as x: print('FAILED',l['id'],repr(x),flush=True); log.append(dict(id=l['id'],error=repr(x)))
        if not c.alive:                                                              # join again and carry on; gaps.py finds the throw this cost
            try: c.again(); c(*SETUP); noclip(c,False); print('connection dropped at',l['id'],'and joined again',flush=True)
            except OSError: print('connection lost at',l['id'],flush=True); break
        if len(log)%20==0: json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(len(log),'of',len(L),flush=True)
    cs2.stop(p); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(m,'recorded',len(log))
