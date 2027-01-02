"""Group the measured hold-W throws by where they land, with each spawn's own version. Usage (from F:/cs2-data): python code/spawnruns_sum.py  ->  data/holdw_real.json"""
import json,glob,collections,numpy as np
R=[r for f in glob.glob('data/spawnruns/*.json') for r in json.load(open(f))]; S=[r for r in R if r['off']<=12 and r['dev']<=8 and r['turn']<=4]; seen=set(); U=[]
for r in S:
    k=(r['key'],r['rn'],r['steamid'],r['type'],round(r['t'],1))
    if k not in seen: seen.add(k); U.append(r)
D=json.load(open('data/site3.json')); G=collections.defaultdict(list); out=[]
for r in U: G[r['map'],r['side'],r['type']].append(r)
for (m,sd,ty),v in G.items():
    X=np.array([[r['x'],r['y'],r['z']] for r in v]); left=np.ones(len(v),bool); lim={'smoke':150,'molotov':150}.get(ty,200)
    while left.any():
        ix=np.nonzero(left)[0]; d=np.linalg.norm(X[ix][:,None]-X[ix][None],axis=2)<lim; c=ix[int(d.sum(1).argmax())]; k=ix[np.linalg.norm(X[ix]-X[c],axis=1)<lim]; left[k]=False
        if len(k)<4: break
        g=[v[i] for i in k]; land=np.median(X[k],axis=0); t=min(D[m]['targets'],key=lambda q:np.linalg.norm(np.array(q)[:3]-land) if not isinstance(q,str) else 1e9) if isinstance(D[m]['targets'],list) else None; W={}
        for n in sorted({r['spawn'] for r in g}):
            h=[r for r in g if r['spawn']==n]; med=lambda a:round(float(np.median([r[a] for r in h])),2); W[n]=dict(n=len(h),players=len({r['steamid'] for r in h}),yaw=med('yaw'),yawout=round(float(np.median([abs(r['yaw']-med('yaw')) for r in h])),2),pitch=med('pitch'),run=med('run'),t=med('t'),head=med('head'),jump=med('jump'),spread=round(float(np.median([np.hypot(r['x']-np.median([q['x'] for q in h]),r['y']-np.median([q['y'] for q in h])) for r in h]))))
        out.append(dict(map=m,side=sd,type=ty,land=[round(float(x)) for x in land],n=len(g),players=len({r['steamid'] for r in g}),spawns=W))
json.dump(out,open('data/holdw_real.json','w')); print(len(R),'measured',len(U),'straight from spawn')
for f in sorted(out,key=lambda f:(f['map'],-f['n'])): print(f['map'][3:],f['side'],f['type'],f['land'],'n',f['n'],'players',f['players'],'|',' '.join(f"sp{k}:{s['n']}x{s['players']}p yaw{s['yaw']} run{s['run']:.0f}" for k,s in f['spawns'].items()))
