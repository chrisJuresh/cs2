"""Film a molotov that sets off an enemy smoke in mid-flight: the real molotov throw, then the real enemy smoke flying into the fire.
One continuous recording per take: throw the molotov, go to the other side's spawn and throw their smoke the way they do, then watch from the landing cameras.
Usage (from F:/cs2-data): python code/blockfilm.py <tag> [views]   ->  data/capture/<tag>.mkv and <tag>_log.json. Cut with blockcut.py"""
import sys; sys.path.insert(0,'code')
import json,math,os,re,time
import cs2,capture as C
JOB=dict(map='cache',id='cache-ct-m047',side='ct',
    fire=dict(at=[-1200.08,316.87,1615.03],pitch=-28.51,yaw=-47.57,land=[-443,-512,2402]),
    smoke=dict(id='cache-t-s152',start=[2556.14,-94.72,1610.03],pitch=-46.05,yaw=-171.37,T=.71,land=[205,-648,1614]))
VIEWS=dict(roof=[-757.8,-167,2654.4,26,-47.57],            # the landing camera the clip has now
    near=[-641,-294,2534,33,-47.5], low=[-700,-330,2460,20,-35], over=[-560,-330,2600,50,-57])          # closer, from the same side
REL='-attack; -attack2; -jump; -duck; -forward; -back; -left; -right; -sprint'
def clean(c): c(REL+'; r_drawviewmodel 1; '+'; '.join('ent_remove_all '+x for x in('smokegrenade_projectile','inferno','molotov_projectile','flashbang_projectile','hegrenade_projectile')))
def jumpthrow(c,p,y,start=None,T=0):
    """the same key presses as capture.py: pin out, run if there is a run, jump, let go"""
    c('+attack'); time.sleep(.42); up=time.time()
    if start: c('+forward'); up+=T-.11
    time.sleep(max(0,up-.05-time.time())); c('+jump'); time.sleep(.05); rel=c(f'setang {p:.3f} {y:.3f} 0; -attack'); when,m=C.lines(c,rel,r'sv_throw_\w+'+C.N*9,.7); time.sleep(.03); c('-forward; -jump'); return up if start else None,rel,when,m
RAW=None
def practise(c):
    """throw their smoke once the way they do, and keep the line the server prints: the same words typed in send off the same smoke"""
    global RAW
    S=JOB['smoke']; clean(c); c(C.SLOT['smoke']); C.place(c,S['start'],S['pitch'],S['yaw']); time.sleep(1.2); _,rel,w,m=jumpthrow(c,S['pitch'],S['yaw'],True,S['T']); print('server line:',m and m.string,flush=True)
    RAW=re.search(r'sv_throw_\w+(?: -?[\d.]+)+',m.string).group(0); when,m=C.lines(c,rel,r'threw smokegrenade\w* \[(-?\d+) (-?\d+) (-?\d+)\]',10); print('by hand it landed at',m and m.groups(),round(when-w,2) if m else '',flush=True)
    clean(c); t=time.time(); c(RAW); when,m=C.lines(c,t,r'threw smokegrenade\w* \[(-?\d+) (-?\d+) (-?\d+)\]',10); print('typed in it landed at',m and m.groups(),flush=True); return bool(m)
def take(c,name,view,log,gap):
    F,S=JOB['fire'],JOB['smoke']; cuts=[]; go=lambda s,p,y:(C.place(c,s,p,y),cuts.append(time.time())); clean(c)
    c('sv_regeneration_force_on 1; god 1; '+C.SLOT['molotov']); go(F['at'],F['pitch'],F['yaw']); e=dict(id=JOB['id'],view=name,cuts=cuts,gap=gap); time.sleep(1); c(f"setang {F['pitch']:.3f} {F['yaw']:.3f} 0"); e['aim']=time.time(); time.sleep(.6)
    _,e['rel'],when,m=jumpthrow(c,F['pitch'],F['yaw'])
    if not m: print('no molotov left the hand',flush=True); C.arm(c,JOB['side']); return
    e['spawn']=when; e['burst']=when+2; time.sleep(max(0,when+.8-time.time()))
    if RAW:
        c('r_drawviewmodel 0'); fly=C.noclip(c,True); go([view[0],view[1],view[2]-64],view[3],view[4]); e['cam']=cuts[-1]; time.sleep(max(0,e['burst']+gap-2.4-time.time())); e['rel2']=w2=c(RAW); e['spawn2']=w2
        return finish(c,e,log,go,fly,w2)
    # across to their spawn
    c(C.SLOT['smoke']); go(S['start'],S['pitch'],S['yaw']); time.sleep(max(.75,e['burst']+gap-2.4-S['T']-.45-time.time())); e['run2'],e['rel2'],w2,m2=jumpthrow(c,S['pitch'],S['yaw'],True,S['T'])
    if not m2: print('no smoke left the hand',flush=True); C.arm(c,JOB['side']); return
    e['spawn2']=w2; c('r_drawviewmodel 0'); fly=C.noclip(c,True); go([view[0],view[1],view[2]-64],view[3],view[4]); e['cam']=cuts[-1]
    finish(c,e,log,go,fly,w2)
def finish(c,e,log,go,fly,w2):
    S,name,gap,cuts=JOB['smoke'],e['view'],e['gap'],e['cuts']
    when,m=C.lines(c,e['rel'],r'threw (?:molotov|incgrenade|inferno)\w* \[(-?\d+) (-?\d+) (-?\d+)\]',max(.2,e['burst']+.5-time.time())); e['fire_at']=[int(m[i]) for i in(1,2,3)] if m else None
    when,m=C.lines(c,e['rel2'],r'threw smokegrenade\w* \[(-?\d+) (-?\d+) (-?\d+)\]',max(.5,w2+9-time.time()))
    if m: e['pop']=when; e['pop_at']=[int(m[i]) for i in(1,2,3)]; e['short']=round(math.dist(e['pop_at'],S['land'])); e['after']=round(when-w2,2)
    time.sleep(2.6); e['end']=time.time(); main=json.load(open(f"data/capture/{JOB['map']}_cams.json")).get(S['id'])
    if m and main: go([main[0],main[1],main[2]-64],main[3],main[4]); e['main']=cuts[-1]; time.sleep(1.8); e['main_end']=time.time()
    if fly: C.noclip(c,False)
    log.append(e); print(name,'gap',gap,'fire',e['fire_at'],'| smoke went off at',e.get('pop_at'),e.get('after'),'s after the throw,',e.get('short'),'short of B main',flush=True)
if __name__=='__main__':
    tag=sys.argv[1]; names=sys.argv[2].split(',') if len(sys.argv)>2 else list(VIEWS); c=cs2.attach(); log=[]; C.load(c,JOB['map'],JOB['side']); q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
    if not practise(c): RAW=None
    for n in names: take(c,n,VIEWS[n],log,2.6)
    cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(JOB['map'],'recorded',len(log),'takes')
