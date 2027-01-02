"""Practise each throw until it lands where the pro's did, holding the crosshair still the whole time, then save exactly how.
Built from the pro's own movement, 64 times a second (rawthrows.py): standing or crouched, run keys, how long after the jump it left the hand, ladders and slopes.
After each try the game says where the grenade left from and how fast; the aim, the run and the timing are corrected from that, so no turn is needed at the end.
Usage (from F:/cs2-data): python code/exact.py <map> [ids,comma]   ->  data/capture/exact.json {id: {...,miss,tries}}   (RAW=rawthrows2, TRIES=8, ONLY=number of pros' versions to try)"""
import sys; sys.path.insert(0,'code')
import json,math,os,re,time
import numpy as np
import props
POW=dict(left=1,both=.5,right=0); WALL={'mirage-t-s262':['right']}          # a strafe key held into a wall the whole time: a slow slide on the ground, a drift in the air
LIM=dict(smoke=60,molotov=60,flash=100,he=100); KEYS=[['forward'],['forward','left'],['forward','right'],['left'],['right'],['back'],['back','left'],['back','right']]
rad=math.radians
def power(b): return 675*(.7*POW[b]+.3)
def aimvec(p,y): a=rad(p-(90-abs(p))/9); return np.array([math.cos(a)*math.cos(rad(y)),math.cos(a)*math.sin(rad(y)),-math.sin(a)])
def toangles(v):
    """the view angles that send a throw along v: undo the lift the game adds to every throw"""
    n=v/np.linalg.norm(v); a=-math.degrees(math.asin(n[2])); y=math.degrees(math.atan2(n[1],n[0])); p=(a+10)/(1+1/9) if a+10>=0 else (a+10)/(1-1/9); return p,y
def heading(yaw,K):
    a=rad(yaw); f=('forward' in K)-('back' in K); s=('left' in K)-('right' in K); x=f*math.cos(a)-s*math.sin(a); y=f*math.sin(a)+s*math.cos(a); n=math.hypot(x,y) or 1; return np.array([x/n,y/n])
def interp(x,X,Y): return float(np.interp(x,X,Y))
FAR=([0,.2,.41,.56,.71,2],[0,14,72,105,139,455]); SPD=([0,120,183,227,240,250],[0,.2,.41,.56,.71,.9])
def plan(l,d):
    """how this throw was made, from the real movement"""
    t=np.array(d['t']); p=np.array(d['p']); g=np.array(d['g'],float); k0=int(np.nonzero(t==0)[0][0]); v=np.zeros((len(p),3)); v[1:-1]=(p[2:,:3]-p[:-2,:3])*32
    n=next((i for i in range(3,len(g)) if g[i,0]-g[0,0]>=3),len(g)-1); dt=(g[n,0]-g[0,0])/64; V=(g[n,1:]-g[0,1:])/dt; V[2]+=160*dt
    d1=(g[1,0]-g[0,0])/64; V1=(g[1,1:]-g[0,1:])/d1; V1[2]+=160*d1
    if np.linalg.norm(V1)-np.linalg.norm(V)>60: V=V1                               # it hit something straight away and lost speed: only the first tick shows how it was thrown
    yaw,pitch=p[k0,4],p[k0,3]; A=aimvec(pitch,yaw); b=min(POW,key=lambda b:abs(np.linalg.norm((V-A*power(b))[:2]/1.25-v[k0-1,:2])+.3*abs(V[2]-A[2]*power(b)-1.25*(v[k0-1,2] if abs(v[k0-1,2])<300 else 0))/1.25)); own=(V-A*power(b))/1.25
    q=[k for k in range(max(2,k0-60),k0+1) if v[k,2]>205 and v[k-1,2]<v[k,2]-60 or v[k,2]>255]; jump=q[-1] if q else None        # the last time the feet left the ground
    while jump and jump>2 and v[jump-1,2]>205: jump-=1
    air=jump is not None and all(v[k,2]<v[k-4,2]+20 for k in range(jump+5,k0+1))and not any(abs(v[k,2])<2 and abs(v[k-2,2])<2 for k in range(jump+5,k0+1)) if jump else False
    if 195<own[2]<240 and jump: air=True                                          # getting up from a crouch in the air makes the height jump about
    ground=p[max(0,jump-2),:3] if air else p[k0,:3]; rise=own[2]; a=rad(pitch-(90-abs(pitch))/9)
    hold=(k0-jump)/64 if air else 0; fast=air and 200<rise<232; up=27 if fast else max(0,(302**2-rise**2)/1600) if air and rise>0 else 57-rise**2/1600 if air else 0
    e=g[0,3]-ground[2]-V[2]/64+math.sin(a)*16-12*(POW[b]-1)-up; duck=36<e<51
    sp=float(np.hypot(*own[:2])); still=[k for k in range(1,k0+1) if np.hypot(*v[k,:2])<3]; T=(k0-still[-1])/64 if still else 9; floor=abs(v[max(1,k0-40):k0,2]).max()<2
    off=(math.degrees(math.atan2(own[1],own[0]))-yaw+180)%360-180 if sp>12 else 0; K=min(KEYS,key=lambda K:abs((math.degrees(math.atan2(*heading(yaw,K)[::-1]))-math.degrees(math.atan2(own[1],own[0]))+180)%360-180)) if sp>12 else []
    ladder=not air and sp<5 and abs(p[k0,2]-round(p[k0,2]*32)/32)>=0 and d.get('lad',False)
    walk=sp<135 and T>.45 and (not air or bool((d['extra'].get('is_walking') or [0]*len(p))[max(0,k0-20)]))
    trail=[[float(q) for q in p[k,:3]] for k in range(k0,0,-1)]
    return dict(fire=l['type']=='smoke' and infire(d),trail=trail,V=[float(x) for x in V],P=[float(x) for x in g[0,1:]],pitch=float(pitch),yaw=float(yaw),btn=b,own=[float(x) for x in own],speed=sp,keys=K,off=float(off),jump=bool(air),hold=float(hold),fast=bool(fast),duck=bool(duck),eyes=float(e),T=float(T),still=[float(x) for x in p[still[-1],:3]] if still else None,ground=[float(x) for x in ground],walk=bool(walk),fly=float((g[np.nonzero(np.linalg.norm(np.diff(g[:,1:],axis=0),axis=1)>.05)[0][-1]+1,0]-g[0,0])/64),land=[float(x) for x in g[-1,1:]],who=d['k'],own_=d['own'])
def infire(d):
    """a smoke that stops dead in full flight has come down in a burning molotov: it goes off at once and puts the fire out. Without the fire it would roll on."""
    g=np.array(d['g'],float); v=np.linalg.norm(np.diff(g[:,1:],axis=0),axis=1)/np.maximum(1,np.diff(g[:,0]))*64; k=np.nonzero(v<2)[0]; return bool(len(k) and k[0]>3 and v[max(0,k[0]-2):k[0]].max()>150)
def solve(V,ownz,s,K,yaw0,pitch0,sp0):
    """aim and run speed that give launch velocity V while the keys K push you exactly along the held view"""
    best=None
    for y in np.arange(yaw0-32,yaw0+32.01,.05):
        u=heading(y,K); w=np.array([V[0],V[1],V[2]-1.25*ownz]); U=np.array([u[0],u[1],0])*1.25; b=w@U; A=U@U; C=w@w-s*s; D=b*b-A*C
        if D<0: continue
        for sp in((b-math.sqrt(D))/A,(b+math.sqrt(D))/A):
            if not 0<=sp<=246: continue
            r=w-U*sp; p,yy=toangles(r); e=abs((yy-y+180)%360-180)
            if e<.06: c=abs((y-yaw0+180)%360-180)+abs(p-pitch0)+abs(sp-sp0)/25; best=min(best,(c,float(p),float(y),float(sp))) if best else (c,float(p),float(y),float(sp))
    return best
def wish(x):
    """start values for the practice: aim, keys, speed"""
    x=dict(x); x['aim']=[x['pitch'],x['yaw']]
    if x.get('wall'): x['keys']=x['wall']; x['T']=max(x['hold']+.25,min(x['T'],.7)); return x
    if x['keys'] and x['speed']>40:
        o=[(r,K) for K in KEYS for r in [solve(np.array(x['V']),x['own'][2],power(x['btn']),K,x['yaw'],x['pitch'],x['speed'])] if r]
        if o: r,K=min(o,key=lambda q:q[0][0]); x['keys']=K; x['aim']=[r[1],r[2]]; x['speed']=r[3]
        else: x['noaim']=True
    return x
N=r' (-?[\d.]+)'
def practise(c,C,l,x,tries):
    """throw, read, correct, until it lands. Keeps the closest."""
    x=wish(x); SL=C.SLOT[l['type']]; B={'left':['attack'],'right':['attack2'],'both':['attack','attack2']}[x['btn']]; rel='; '.join('-'+b for b in B); P,V=np.array(x['P']),np.array(x['V']); s=power(x['btn']); K=x['keys']; moving=bool(K) and x['speed']>12; wall=bool(x.get('wall')); airrun=moving and x['jump'] and x['T']<=x['hold']+.06 and not wall
    hold=(.05 if x['fast'] else max(.02,(302-x['own'][2])/800-.01)) if x['jump'] else 0; p,y=x['aim']; sp=x['speed']; T=0
    if moving: T=min(x['T'],1.2) if x['T']<1.25 else interp(sp,*SPD); T=max(T,.06)
    lad=x.get('ladder'); u=heading(y,K) if moving else np.zeros(2); dist=(interp(max(0,T-hold),*FAR) if not airrun else 0)*(.55 if x['walk'] else 1)
    base=np.array(x['still'] if moving and x['T']<1.25 and x['still'] else [*(np.array(x['ground'][:2])-u*dist),x['ground'][2]]); shift=np.zeros(3); best=None; out=[]
    if moving and not wall and not airrun and not(x['T']<1.25 and x['still']):                     # start where the pro really ran, at that distance: the ground there is known to be clear
        q=min(x['trail'],key=lambda q:abs(math.hypot(q[0]-x['ground'][0],q[1]-x['ground'][1])-dist)); base[2]=q[2]
        if math.hypot(q[0]-base[0],q[1]-base[1])<14: base[:2]=q[:2]
    cut=1.; flipped=False
    if x.get('seed'): q=x['seed']; x['duck']=q['duck']; p,y,T,hold=q['pitch'],q['yaw'],q['T'],q['hold']; base=np.array(q['start'],float); base[2]-=1          # the launch is right already: start from it
    for k in range(tries):
        if out.count('no throw')>3: break
        c('-attack; -attack2; -jump; -duck; -forward; -back; -left; -right; -sprint; '+SL+'; ent_remove_all smokegrenade_projectile; ent_remove_all molotov_projectile; ent_remove_all inferno; ent_remove_all flashbang_projectile; ent_remove_all hegrenade_projectile'); time.sleep(.1)
        if x['fire']: props.wait(props.drop(c,[dict(kind='molotov',at=x.get('burn') or x['land'])])); c('r_drawviewmodel 1; '+SL); time.sleep(.5)
        q=[float(v) for v in base+shift]; at=C.spot(c,q,False)
        if not at: out.append('stuck'); shift=shift+np.array([-u[0]*4,-u[1]*4,2]) if moving else shift+[0,0,4]; continue
        if x['duck']: c('+duck')
        C.place(c,at,p,y); time.sleep(.8)
        if lad: c('+forward'); time.sleep(.06); c('-forward'); time.sleep(.25)
        if x['duck'] or lad or moving: c(f'setang {p:.3f} {y:.3f} 0')
        if x['walk']: c('+sprint')
        c('; '.join('+'+b for b in B)); time.sleep(.45); t0=time.time(); keys='; '.join('+'+b for b in K)
        ev=sorted(([(0,keys)] if moving else [])+([(max(0,T-hold) if not airrun else 0,'+jump')] if x['jump'] else [])+[(hold if airrun or not moving else max(T,hold),f'setang {p:.3f} {y:.3f} 0; {rel}')],key=lambda e:e[0])
        for w,cmd in ev: time.sleep(max(0,t0+w-time.time())); sent=c(cmd)
        when,m=C.lines(c,sent,r'sv_throw_\w+'+N*9,.8); time.sleep(.03); c('-forward; -back; -left; -right; -jump; -sprint; -duck')
        if not m: out.append('no throw'); C.arm(c,l['side']); c(SL); time.sleep(.5); continue
        z=[float(m[i]) for i in range(1,10)]; G=np.array(z[6:]); E=np.array(z[:3])+G/64-P; dV=G-V
        w2,m2=C.lines(c,sent,r'threw \w+ \['+r'(-?\d+) (-?\d+) (-?\d+)\]',x['fly']+3.5 if l['type']!='smoke' else min(14,8+3.5)); at2=[int(m2[i]) for i in(1,2,3)] if m2 else None; miss=round(math.dist(at2,x['land'])) if at2 else 9999
        if moving and not wall and not airrun and float(((G-aimvec(p,y)*s)[:2]/1.25)@heading(y,K))<sp*.35 and T>=.3 and not(x['T']<1.25 and x['still'] and k<2): cut*=.8; T=T*.8; base[:2]=np.array(x['ground'][:2])-u*interp(max(0,T-hold),*FAR)*(.55 if x['walk'] else 1); shift=shift*0; out.append(('blocked',round(T,2))); continue      # something in the way of the run: set off from closer
        r=dict(miss=miss,start=at,pitch=round(p,3),yaw=round(y,3),T=round(T,3),hold=round(hold,3),keys=K if moving else [],duck=x['duck'],jump=x['jump'],walk=x['walk'],ladder=bool(lad),airrun=bool(airrun),btn=x['btn'],E=[round(float(v),1) for v in E],dV=[round(float(v)) for v in dV],at=at2,ground=x['ground'],P=x['P'],V=x['V'],who=x['who'],fly=x['fly'],land=x['land'],turned=0,wall=wall,fire=x['fire'],burn=x.get('burn')); out.append((miss,r['E'],r['dV'],round(p-x['pitch'],1),round((y-x['yaw']+180)%360-180,1)))
        if best is None or miss<best['miss']: best=r
        if x['fire'] and at2 and 12<miss<260 and max(map(abs,E))<6 and max(map(abs,dV))<16: x['burn']=[a+b-c_ for a,b,c_ in zip(x.get('burn') or x['land'],x['land'],at2)]; x['burn'][2]=x['land'][2]; continue      # it goes off where it meets the flames: move the fire, not the throw
        if k>=2 and miss>LIM[l['type']] and max(map(abs,r['E']))<4 and max(map(abs,r['dV']))<9 and not x.get('seed'): best=r if best['miss']>LIM[l['type']] else best; break
        if miss<=12 or (miss<=LIM[l['type']]*.5 and k>=3): break
        if x['jump'] and dV[2]<-150:
            if x['fast'] and moving: hold=min(hold+.03,.2)                            # still dropping off a step when jump was pressed: press it earlier, as the pro did
            continue                                         # the jump did not register: same again
        if not flipped and not x['ladder'] and not moving and abs(abs(E[2])-18)<2.5 and max(map(abs,dV))<25 and bool(E[2]<0)==bool(x['duck']): x['duck']=not x['duck']; flipped=True; continue      # exactly the crouch height out: the stance was read wrong
        if max(map(abs,E))>200: shift=shift*0; continue                                # fell out of the map: back to the pro's own spot
        got=(G-aimvec(p,y)*s)/1.25; need=V-1.25*got                                   # what the aim has to add, given how the player really moved
        if moving and not airrun and not wall:
            u=heading(y,K); ds=sp-float(got[:2]@u); T=max(.1,min(1.3,T+max(-.15,min(.15,ds/(420 if sp<200 else 260))))) if abs(ds)>6 else T
            o=solve(V,got[2] if x['jump'] or abs(got[2])>15 else x['own'][2],s,K,x['yaw'],x['pitch'],sp); 
            if o: p,y,sp=o[1],o[2],o[3]
        elif abs(np.linalg.norm(need)-s)<90: p,y=toangles(need)
        if x['jump'] and not x['fast']: hold=max(.02,min(.75,hold+max(-.08,min(.08,(got[2]-x['own'][2])/800))))
        shift=shift-np.array([E[0],E[1],0])*(1 if k<5 else .6)
        if not x['jump'] and not lad and 1.5<abs(E[2])<30 and not moving: shift[2]-=E[2]
        if lad: shift[2]-=E[2]
    return best,out
if __name__=='__main__':
    import capture as C,cs2
    m=sys.argv[1]; D=json.load(open('data/site3.json'))['de_'+m]; T={l['id']:l for l in D['lineups']}; R=json.load(open(f"data/capture/{os.environ.get('RAW','rawthrows2')}.json")); ids=sys.argv[2].split(',') if len(sys.argv)>2 else [i for i in R if i in T]; LAD=set(os.environ.get('LADDER','').split(','))
    F='data/capture/exact.json'; out=json.load(open(F)) if os.path.exists(F) else {}; c=cs2.attach(); side=None; W=json.load(open('data/capture/results.json'))
    for i in sorted(ids,key=lambda i:T[i]['side']):
        l=T[i]
        if l['side']!=side: (C.load(c,m,l['side']) if side is None and not os.environ.get('NOLOAD') else C.team(c,l['side'])); side=l['side']
        best=None
        for d in R[i][:int(os.environ.get('ONLY','3'))]:
            x=plan(l,d); x['ladder']=i in LAD; x['wall']=WALL.get(i)
            first=W.get(i,{}).get('doors') or 'shut'; near=None
            for st in [first]+[q for q in('shut','open','away','toward','gone') if q!=first]:
                if near is not None and not near: break                              # the launch itself was off: other doors will not help
                C.swing(c,dict(l,stand=x['ground'],pitch=x['pitch'],yaw=x['yaw']),st); b,o=practise(c,C,l,x if near is None else dict(x,seed=near),int(os.environ.get('TRIES','8')) if near is None else 2); print(time.strftime('%X'),i,'pro',d['k'].split('/')[0],'own' if d['own'] else '','|',x['btn'],'duck' if x['duck'] else '','jump %.2f rise %.0f'%(x['hold'],x['own'][2]) if x['jump'] else 'ground','keys','-'.join(x['keys']),'speed %.0f T %.2f'%(x['speed'],x['T']),'doors',st,'|',' '.join(str(q) for q in o),flush=True)
                if b: b['doors']=st
                if b and (not best or b['miss']<best['miss']): best=b
                if near is None: near=b and max(map(abs,b['E']))<6 and max(map(abs,b['dV']))<16 and b
                if b and b['miss']<=LIM[l['type']]: break
            if best and best['miss']<=LIM[l['type']]*.5: break
        if best and (i not in out or best['miss']<=out[i]['miss'] or os.environ.get('FORCE')):
            out=json.load(open(F)) if os.path.exists(F) else {}; out[i]=best; json.dump(out,open(F,'w'))
        print('  ==',i,best and best['miss'],'was',W.get(i,{}).get('miss'),flush=True)
