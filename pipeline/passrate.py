"""For a fire spot: in how many rounds an enemy smoke came past while it burned (or within 8 s either side), and how many it stopped short. Usage: python code/passrate.py map side x y z [radius]"""
import os,sys; os.environ.setdefault('POLARS_MAX_THREADS','4')
import glob,json,polars as pl,numpy as np
J=[a.split(',') for a in sys.argv[1:]]; maps={j[0] for j in J}
for mp in sorted(maps):
    m='de_'+mp; A=pl.concat([pl.scan_parquet(f).filter(pl.col('type').is_in(['smoke','molotov'])&pl.col('key').str.ends_with(m)).select('key','rn','type','side','t','fly','x','y','z','sx','sy','sz','pitch','yaw','jump',pl.col('steamid').cast(pl.String),path=pl.col('path').cast(pl.List(pl.Float64))).collect() for f in glob.glob('data/throws_*.parquet') if '_test' not in f],how='diagonal_relaxed').unique(['key','rn','steamid','type','t']); B={(o['key'],o['rn'],round(o['st'],3),o['by']):o for o in json.load(open(f'data/smokeblock_{mp}.json'))}; sp={}
    for k,r,sd,t,fl,sid,p in A.filter(pl.col('type')=='smoke').select('key','rn','side','t','fly','steamid','path').iter_rows(): sp.setdefault((k,r),[]).append((sd,t,fl,sid,np.array(p[:len(p)//3*3]).reshape(-1,3)))
    for _,sd,x,y,z,*rr in [j for j in J if j[0]==mp]:
        f=np.array([float(x),float(y),float(z)]); R=float(rr[0]) if rr else 120; e=A.filter((pl.col('type')=='molotov')&(pl.col('side')==sd)&((pl.col('x')-f[0])**2+(pl.col('y')-f[1])**2<R*R)&((pl.col('z')-f[2]).abs()<70)); by=dict(during=[0,0],late=0,never=0); far=0; who=set(); st={}
        for k,rn,t,fl,sid,sx,sy,sz,pi,ya,ju in e.select('key','rn','t','fly','steamid','sx','sy','sz','pitch','yaw','jump').iter_rows():
            up=t+fl; d=0; s=0
            for w in sp.get((k,rn),[]):
                if w[0]==sd or len(w[4])<4: continue
                near=np.nonzero(np.linalg.norm((w[4]-f)*[1,1,.45],axis=1)<170)[0]
                if not len(near): continue
                at=w[1]+near[0]*6/64
                if up-.3<at<up+7: d=1; o=B.get((k,rn,round(w[1],3),w[3])); s|=bool(o and (o.get('short') or 0)>=150)
            by['during'][0]+=d; by['during'][1]+=s
            if s: who.add(sid)
            if sx is not None: st.setdefault((round(sx/90),round(sy/90)),[]).append((s,sid,sx,sy,sz,pi,ya,ju,t))
        print(f"{mp} {sd} {[round(v) for v in f]}: {e.height} throws by {e['steamid'].n_unique()}, a smoke came past while it burned in {by['during'][0]} rounds, stopped short in {by['during'][1]} (by {len(who)} players)")
        for c,v in sorted(st.items(),key=lambda q:-len(q[1]))[:4]: a=np.array([x[2:7] for x in v],float); print('    from',np.median(a,0).round(1).tolist(),len(v),'throws by',len({x[1] for x in v}),'stopped',sum(x[0] for x in v),'jump %.0f%%'%(100*np.mean([bool(x[7]) for x in v])),'at %.0f s'%np.median([x[8] for x in v]))
