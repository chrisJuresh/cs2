"""Like blockfilm.py, for a smoke that is in the air longer than the molotov: their smoke goes first, then yours meets it on the ground.
Usage (from F:/cs2-data): python code/blockfilm2.py <tag> [views]   ->  data/capture/<tag>.mkv and <tag>_log.json. Cut with blockcut.py"""
import sys; sys.path.insert(0,'code')
import json,math,time
import cs2,capture as C
from blockfilm import clean,jumpthrow
JOB=dict(map='nuke',id='nuke-ct-m026',side='ct',
    fire=dict(start=[1524.55,-949.29,-413.97],pitch=-4.53,yaw=-122.52,T=.71,land=[757,-2154,-413]),
    smoke=dict(id='nuke-t-s112',start=[-1268.03,-1162.1,-414.97],pitch=-45.16,yaw=-24.9,land=[927,-2181,-414]))
VIEWS=dict(land=[1008.2,-1759.7,-160,26,-122.5],wide=[1120,-1700,-110,24,-133],side=[502.8,-1984.2,-115.9,38,-28])
def runthrow(c,p,y,T):
    """pin out, run, let go while running: no jump"""
    c('+attack'); time.sleep(.42); run=time.time(); c('+forward'); time.sleep(T); rel=c(f'setang {p:.3f} {y:.3f} 0; -attack'); when,m=C.lines(c,rel,r'sv_throw_\w+'+C.N*9,.7); time.sleep(.1); c('-forward'); return run,rel,when,m
def take(c,name,view,log):
    F,S=JOB['fire'],JOB['smoke']; cuts=[]; go=lambda s,p,y:(C.place(c,s,p,y),cuts.append(time.time())); clean(c)
    c('sv_regeneration_force_on 1; god 1; '+C.SLOT['smoke']); go(S['start'],S['pitch'],S['yaw']); e=dict(id=JOB['id'],view=name,cuts=cuts); time.sleep(1.3); _,e['rel2'],w2,m=jumpthrow(c,S['pitch'],S['yaw'])
    if not m: print('no smoke left the hand',flush=True); C.arm(c,JOB['side']); return
    e['spawn2']=w2; time.sleep(.12); c(C.SLOT['molotov']); go(F['start'],F['pitch'],F['yaw']); e['aim']=time.time(); time.sleep(1.0)
    e['run'],e['rel'],when,m=runthrow(c,F['pitch'],F['yaw'],F['T'])
    if not m: print('no molotov left the hand',flush=True); C.arm(c,JOB['side']); return
    e['spawn']=when; time.sleep(.55); c('r_drawviewmodel 0'); fly=C.noclip(c,True); go([view[0],view[1],view[2]-64],view[3],view[4]); e['cam']=cuts[-1]
    a,m=C.lines(c,e['rel'],r'threw (?:molotov|incgrenade|inferno)\w* \[(-?\d+) (-?\d+) (-?\d+)\]',3); e['burst']=a; e['fire_at']=[int(m[i]) for i in(1,2,3)] if m else None
    a,m=C.lines(c,e['rel2'],r'threw smokegrenade\w* \[(-?\d+) (-?\d+) (-?\d+)\]',9)
    if m: e['pop']=a; e['pop_at']=[int(m[i]) for i in(1,2,3)]; e['short']=round(math.dist(e['pop_at'],S['land'])); e['after']=round(a-w2,2)
    time.sleep(3); e['end']=time.time()
    if fly: C.noclip(c,False)
    log.append(e); print(name,'fire',e['fire_at'],'%.2f s after the smoke left'%(e['burst']-w2) if e['burst'] else '','| smoke went off at',e.get('pop_at'),e.get('after'),'s after its throw,',e.get('short'),'short',flush=True)
if __name__=='__main__':
    tag=sys.argv[1]; names=sys.argv[2].split(',') if len(sys.argv)>2 else list(VIEWS); c=cs2.attach(); log=[]; C.load(c,JOB['map'],JOB['side']); q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
    for n in names: take(c,n,VIEWS[n],log)
    cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(JOB['map'],'recorded',len(log),'takes')
