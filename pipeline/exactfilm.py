"""Film the throws that exact.py worked out: one try each, exactly as practised, the crosshair still from the run to the throw.
Usage (from F:/cs2-data): PROPS=1 python code/exactfilm.py <map> [ids,comma]   ->  data/capture/<map>_retry_exact.mkv and _log.json, which results.py, cut.py and publish.py read (alt "x")"""
import sys; sys.path.insert(0,'code')
import json,math,os,re,time
import cs2,props,capture as C
from exact import N,LIM,heading
import numpy as np
def film(c,l,x,cam,wish,log):
    cuts=[]; go=lambda s,p,y:(C.place(c,s,p,y),cuts.append(time.time())); p,y=x['pitch'],x['yaw']; K=x['keys']; moving=bool(K); B={'left':['attack'],'right':['attack2'],'both':['attack','attack2']}[x['btn']]; rel='; '.join('-'+b for b in B)
    c('-attack; -attack2; -jump; -duck; -forward; -back; -left; -right; -sprint; r_drawviewmodel 1; ent_remove_all smokegrenade_projectile; ent_remove_all inferno; ent_remove_all molotov_projectile; ent_remove_all flashbang_projectile; ent_remove_all hegrenade_projectile')
    if x.get('fire'): wish=[w for w in wish or [] if w['kind']!='molotov' or math.dist(w['at'][:2],x['land'][:2])>250]+[dict(kind='molotov',at=x.get('burn') or x['land'])]
    full=props.drop(c,wish); c(C.SLOT[l['type']]); still=x.get('ground') if moving and not x['airrun'] and not x.get('wall') else None; at=C.spot(c,still) if still else x['start']; at=at or x['start']
    def height():
        g=[re.search('setpos'+r' (-?[\d.]+)'*3,q) for q in c.ask('getpos',pat='setpos -?\\d',limit=.5)]; g=[q for q in g if q]; return float(g[-1][3]) if g else None
    def climb(s):
        """get hold of the ladder: the game only lets you on when you move into it, and how long after a teleport that works varies. Says how high the eyes end up after a second and a half."""
        for way in range(7):
            go(s,p,y)
            if way in(0,4): C.spot(c,s); go(s,p,y); time.sleep(.8); c('+forward'); time.sleep(.06); c('-forward')          # as in practice
            elif way in(1,5): c('+forward'); time.sleep(.06 if way==1 else .12); c('-forward')
            elif way in(2,6): c('-forward; +forward'); go([s[0]-math.cos(math.radians(y))*-2,s[1]+math.sin(math.radians(y))*2,s[2]],p,y); time.sleep(.1); c('-forward')
            else: go([s[0],s[1],s[2]+6],p,y); c('+forward'); time.sleep(.2); c('-forward')
            time.sleep(1.5); z=height(); print('   ladder way',way,'eyes at',z,'wanted',round(s[2]+74.4,1),flush=True)
            if z is not None and abs(z-s[2]-64)<40: return
    def stand(s):
        if x['ladder']: return climb(s)
        go(s,p,y)
    if x['duck']: c('+duck')
    stand(at); e=dict(id=l['id'],spot=at,cuts=cuts,how=dict(move='stand' if not moving or x['airrun'] or x.get('wall') else 'walk' if x['walk'] else 'run',jump=x['jump'],dir='-'.join(K) if moving else None,air=bool(x['airrun'] or x.get('wall'))),alt='x',held=True,start=x['start'] if moving and not x['airrun'] and not x.get('wall') else None,T=x['T'],doors=x['doors'],pitch=p,yaw=y)
    if wish: e['props']=len(wish)
    time.sleep(.95); props.wait(full); c(f'setang {p:.3f} {y:.3f} 0'); e['aim']=time.time(); time.sleep(.45)
    if still or x['start']!=at: stand(x['start']); time.sleep(.8); c(f'setang {p:.3f} {y:.3f} 0')
    if x['walk']: c('+sprint')
    T,hold,air=x['T'],x['hold'],x['airrun']; c('; '.join('+'+b for b in B)); time.sleep(.45); t0=time.time(); keys='; '.join('+'+b for b in K)
    if moving: e['run']=t0
    ev=sorted(([(0,keys)] if moving else [])+([(max(0,T-hold) if not air else 0,'+jump')] if x['jump'] else [])+[(hold if air or not moving else max(T,hold),f'setang {p:.3f} {y:.3f} 0; {rel}')],key=lambda q:q[0])
    for w,cmd in ev: time.sleep(max(0,t0+w-time.time())); e['rel']=c(cmd)
    when,m=C.lines(c,e['rel'],r'sv_throw_\w+'+N*9,.7); c('-forward; -back; -left; -right; -jump; -sprint')
    if not m: C.arm(c,l['side']); c('-duck'); return
    e['v']=[round(float(m[i])) for i in(7,8,9)]; e['p']=[round(float(m[i]),1) for i in(1,2,3)]; e['spawn']=when or e['rel']+.1; land=e['spawn']+x['fly']; more=[]
    if cam and isinstance(cam[0],list): cam,more=cam[0],cam[1:] if l['type']!='he' else []
    if l['type']!='flash' and cam:
        time.sleep(max(0,min(e['spawn']+.7,land-.45)-time.time())); c('-duck; r_drawviewmodel 0'); fly=C.noclip(c,True); go([cam[0],cam[1],cam[2]-64],cam[3],cam[4]); e['cam']=cuts[-1]; time.sleep(max(0,land-time.time()))
    elif l['type']=='flash': time.sleep(max(0,land-.14-time.time())); e['off']=time.time(); c(f'-duck; setang 80 {(y+180)%360:.1f} 0')
    when,m=C.lines(c,e['rel'],r'threw \w+ \['+r'(-?\d+) (-?\d+) (-?\d+)\]',max(.5,land+(3 if l['type']=='smoke' else 1)-time.time()))
    if m: e['at']=[int(m[i]) for i in(1,2,3)]; e['land']=when; e['miss']=round(math.dist(e['at'],x['land']))
    else: e['land']=land
    time.sleep(max(0,e['land']+{'smoke':1.7,'molotov':1.7,'he':.6,'flash':.3}[l['type']]-time.time())); e['end']=time.time()
    if 'cam' in e and more:
        e['views']=[]
        for v in more: go([v[0],v[1],v[2]-64],v[3],v[4]); time.sleep(1.45); e['views'].append([cuts[-1],time.time()])
    if 'cam' in e and fly: C.noclip(c,False)
    c('-duck; r_drawviewmodel 1'); log.append(e); print(time.strftime('%X'),l['id'],e.get('miss'),'practised',x['miss'],flush=True)
if __name__=='__main__':
    m=sys.argv[1]; X=json.load(open('data/capture/exact.json')); T={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']}; ids=sys.argv[2].split(',') if len(sys.argv)>2 else [i for i in X if i in T and X[i]['miss']<=LIM[T[i]['type']]]
    PR=props.wanted(m); cams=json.load(open(f'data/capture/{m}_cams.json')); f2=f'data/capture/{m}_cams2.json'; cams2=json.load(open(f2)) if os.path.exists(f2) else {}; cams={**cams,**{i:v[0] for i,v in cams2.items() if i not in cams}}; tag=os.environ.get('TAG') or m+'_retry_exact'; c=cs2.attach(); log=[]; side=None
    for i in sorted(ids,key=lambda i:(T[i]['side'],T[i]['type'],i)):
        l,x=T[i],X[i]
        if l['side']!=side:
            if side is None: C.load(c,m,l['side']); q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
            else: C.team(c,l['side'])
            side=l['side']
        TUNE=[float(t) for t in os.environ['TUNE'].split(',')] if os.environ.get('TUNE') else None          # other run lengths to try, when the run filmed faster than it was practised
        for k in range(len(TUNE) if TUNE else 6):          # the same launch can still come down elsewhere: in practice a door or a pane of glass was out of the way from a throw before, or another smoke put the fire out
            st=x['doors'] if k<2 or x['ladder'] or TUNE else ['gone','open','away',x['doors']][k-2]; alone=x.get('fire') and k in(1,3,4,5)
            C.swing(c,dict(l,stand=x['start'],pitch=x['pitch'],yaw=x['yaw']),st); n=len(log); film(c,l,dict(x,doors=st,**(dict(T=TUNE[k]) if TUNE else {})),cams.get(i),None if alone else PR.get(i),log)
            if len(log)>n and log[-1].get('miss',9999)<=max(25,min(LIM[l['type']],x['miss']+15)): break
    cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(m,'recorded',len(log),'throws of',len(ids),'lineups')
