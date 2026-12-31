"""Choose which pro's throw stands for each lineup: the steadiest one that lands in the usual place. Keeps three spares for lineups the game run misses.
-> data/site3.json (site2.frozen with better examples, same ids and names), data/capture/release.json, data/capture/alts.json"""
import polars as pl, numpy as np, json, math, copy, collections
D=json.load(open('data/site2.frozen.json')); REL={}; ALT={}; swapped=0; why=collections.Counter(); strength=lambda v:'right' if v<320 else 'both' if v<560 else 'left'
def move(r): return None
for m,M in D.items():
    T=pl.read_parquet(f'data/throws_by_map/{m}.parquet'); C={k:T[k].to_numpy() for k in('sx','sy','sz','x','y','z','pitch','yaw','rel_speed','ground_speed','airticks','strength_v','jump','crouch','x0','y0','z0')}; ty=T['type'].to_numpy(); sd=T['side'].to_numpy()
    a=np.radians(C['pitch']-(90-np.abs(C['pitch']))/9); b=np.radians(C['yaw']); sp=675*np.select([C['strength_v']<320,C['strength_v']<560],[.3,.65],1.); P=T['path'].to_list()
    p1=np.array([q[3:5] if len(q)>=6 else [np.nan]*2 for q in P],float); V=(p1-np.c_[C['x0'],C['y0']])*64/6; pv=(V-np.c_[np.cos(a)*np.cos(b)*sp,np.cos(a)*np.sin(b)*sp])/1.25; n=np.hypot(*pv.T); clean=np.abs(n-C['rel_speed'])<25
    for l in M['lineups']:
        s,e=l['stand'],l['land']; dy=np.abs((C['yaw']-l['yaw']+180)%360-180)
        k=(ty==l['type'])&(sd==l['side'])&(np.hypot(C['sx']-s[0],C['sy']-s[1])<30)&(np.abs(C['sz']-s[2])<20)&(np.hypot(C['x']-e[0],C['y']-e[1])<60)&(np.abs(C['z']-e[2])<60)&(np.abs(C['pitch']-l['pitch'])<2.5)&(dy<2.5)&(C['jump']==l['jump'])&(C['crouch']==l['crouch'])&(np.where(C['strength_v']<320,0,np.where(C['strength_v']<560,1,2))=={'right':0,'both':1,'left':2}[l['btn']])
        k&=(C['rel_speed']<40) if l['move']=='stand' else (C['rel_speed']>25)
        i=np.nonzero(k)[0]; 
        if not len(i): why['only itself']+=1; i=np.array([int(np.argmin(np.hypot(C['sx']-s[0],C['sy']-s[1])+dy*5+np.abs(C['pitch']-l['pitch'])*5+np.hypot(C['x']-e[0],C['y']-e[1])))])
        c=np.median(np.c_[C['x'],C['y']][i],0); off=np.hypot(C['x'][i]-c[0],C['y'][i]-c[1])/15
        if l['move']=='stand': cost=off+C['rel_speed'][i]/5+C['ground_speed'][i]/10
        else: cost=off+np.where(clean[i],0,4)+np.abs(C['rel_speed'][i]-np.median(C['rel_speed'][i]))/40
        if l['jump']: cost=cost+np.where((C['airticks'][i]>=7)&(C['airticks'][i]<=15),0,6)
        o=i[np.argsort(cost)]; same=[j for j in o if abs(C['pitch'][j]-l['pitch'])<.02 and dy[j]<.02 and abs(C['x'][j]-e[0])<.1]; pick=[]
        old=float(cost[list(i).index(same[0])]) if same else 99
        for j in ([same[0]] if same and old<=cost.min()+1 else [])+list(o):
            if all(math.hypot(C['sx'][j]-C['sx'][q],C['sy'][j]-C['sy'][q])>1.5 or abs(C['pitch'][j]-C['pitch'][q])>.15 for q in pick): pick.append(int(j))
            if len(pick)==4: break
        def rec(j):
            r=T.row(j,named=True); d=dict(stand=[r['sx'],r['sy'],r['sz']],pitch=r['pitch'],yaw=r['yaw'],fly=r['fly'],land=[r['x'],r['y'],r['z']],path=list(r['path']),key=r['key'],rn=r['rn'],steamid=r['steamid'],at=r['t'],speed=r['rel_speed'],runup=None,dir=None)
            w={x:r[x] for x in('airticks','x0','y0','z0','rel_speed','rel_vz','v0')}; x=dict(rec=d,rel=w,run=None)
            if (l['move']!='stand' and n[j]>25) or (l['move']=='stand' and l['jump'] and 15<r['rel_speed']<60 and clean[j]):     # in the air a held key gives at most 30 units a second
                u=pv[j]/n[j]; mv=math.degrees(math.atan2(u[1],u[0])); g=(mv-r['yaw']+180)%360-180; q=round(g/45)
                x['run']=dict(dir=[float(z) for z in u],speed=round(float(n[j] if clean[j] else r['rel_speed'])),keys=['forward','forward-left','left','back-left','back','back-right','right','forward-right'][q%8],yaw=round((mv-q*45+180)%360-180,2),off=round(g-q*45,1),clean=bool(clean[j]))
            return x
        X=[rec(j) for j in pick]; ALT[l['id']]=X[1:]; REL[l['id']]=dict(X[0]['rel'],run=X[0]['run'])
        if not(same and pick[0]==same[0]): swapped+=1; l.update({k:v for k,v in X[0]['rec'].items()})
        l['dir']=X[0]['run']['keys'] if X[0]['run'] else None; l['air']=bool(l['dir'] and l['move']=='stand')
json.dump(D,open('data/site3.json','w')); json.dump(REL,open('data/capture/release.json','w')); json.dump(ALT,open('data/capture/alts.json','w'))
A=[l for M in D.values() for l in M['lineups']]; print(len(A),'lineups, better example for',swapped,dict(why),'spares',collections.Counter(len(v) for v in ALT.values()))
S=[REL[l['id']]['rel_speed'] for l in A if l['move']=='stand']; print('standing drift p50/90/99',np.percentile(S,[50,90,99]).round(1)); R=[REL[l['id']]['run'] for l in A if l['move']!='stand']; print('moving',len(R),'no run',sum(r is None for r in R),'clean',sum(bool(r and r['clean']) for r in R),'off-key p50/90',np.percentile([abs(r['off']) for r in R if r],[50,90]))
J=[REL[l['id']]['airticks'] for l in A if l['jump']]; print('jump timing outside the snap',sum(not 7<=j<=15 for j in J),'of',len(J))
H=[(REL[l['id']]['run']['keys'],abs(REL[l['id']]['run']['off'])) for l in A if l['air']]; print('hold a key in the air',len(H),collections.Counter(h[0] for h in H),'off-key p50/90',np.percentile([h[1] for h in H],[50,90]).round(1))
