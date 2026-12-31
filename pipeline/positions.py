import sys; sys.path.insert(0,'code')
from common import *
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.spatial import cKDTree
import json
R=rounds(); F=full(R).select('map_uid','real_round','map_name','winner_side')
P=pl.scan_parquet(C+'positions.parquet').filter((pl.col('t')==20)&pl.col('alive')).select('steamid','side','X','Y','Z','place','map_uid','real_round').collect().join(F,on=['map_uid','real_round'])
ok5=P.group_by('map_uid','real_round').agg(pl.len().alias('na')).filter(pl.col('na')==10).drop('na')
EK=pl.read_parquet(C+'events.parquet').filter((pl.col('type')=='kill')&(pl.col('time')<20)).select('map_uid','real_round').unique()
ok5=ok5.join(EK,on=['map_uid','real_round'],how='anti'); P=P.join(ok5,on=['map_uid','real_round']); F=F.join(ok5,on=['map_uid','real_round'])
S=pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','slot','steamid')
E=pl.read_parquet(C+'events.parquet').filter((pl.col('type')=='kill')&(~pl.col('post_end'))).select('map_uid','real_round','a_slot','v_slot','time','seq').sort('map_uid','real_round','seq')
E=E.filter(pl.col('time')>=20).with_columns(first=pl.col('seq')==pl.col('seq').min().over('map_uid','real_round'))
K=E.group_by('map_uid','real_round',pl.col('a_slot').alias('slot')).agg(k=pl.len(),ok=pl.col('first').sum())
D=E.group_by('map_uid','real_round',pl.col('v_slot').alias('slot')).agg(d=pl.len(),od=pl.col('first').sum())
P=P.join(S,on=['map_uid','real_round','steamid']).join(K,on=['map_uid','real_round','slot'],how='left').join(D,on=['map_uid','real_round','slot'],how='left').with_columns(pl.col('k','ok','d','od').fill_null(0))
out={}; asg=[]
for (mp,side),g in P.group_by(['map_name','side'],maintain_order=True):
    X=g.select('X','Y','Z').to_numpy().astype(float); zs=1.6
    lo=X.min(0)-200; cell=np.array([30,30,60.]); I=((X-lo)/cell).astype(int); H=np.zeros(I.max(0)+8); np.add.at(H,tuple(I.T),1)
    sm=gaussian_filter(H,(2.0,2.0,.8)); pk=(sm==maximum_filter(sm,size=(9,9,3)))&(sm>0); idx=np.argwhere(pk); o=np.argsort(-sm[pk]); 
    cen=[]
    for j in o[:60]:
        c=lo+(idx[j]+.5)*cell
        if all(np.linalg.norm((c-d)*[1,1,zs])>210 for d in cen): cen.append(c)
        if len(cen)>=26: break
    cen=np.array(cen); t=cKDTree(cen*[1,1,zs]); d,l=t.query(X*[1,1,zs]); l[d>230]=-1
    g=g.with_columns(c=pl.Series(l)); nr=F.filter(pl.col('map_name')==mp).height
    base=F.filter(pl.col('map_name')==mp).select((pl.col('winner_side')==side).mean()).item(); kd0=g['k'].sum()/max(1,g['d'].sum())
    rows=[]
    for c in range(len(cen)):
        q=g.filter(pl.col('c')==c); 
        if q.height<nr*.08: continue
        rr=q.unique(['map_uid','real_round']); n=rr.height; w=(rr['winner_side']==side).mean()
        xyz=q.select(pl.col('X','Y','Z').median()).row(0); pts=q.select('X','Y','Z').to_numpy(); dd=np.linalg.norm(pts-np.array(xyz),axis=1); m=pts[dd.argmin()]
        ok,od=q['ok'].sum(),q['od'].sum()
        lift=(w-base); se=np.sqrt(base*(1-base)/n); tau=.02; sl=lift*tau**2/(tau**2+se**2)
        kd=(q['k'].sum()+20*kd0)/(q['d'].sum()+20)
        rows.append(dict(c=c,n_player=q.height,x=round(float(m[0]),1),y=round(float(m[1]),1),z=round(float(m[2]),1),n=n,pick=n/nr,win=w,lift=lift,lift_adj=sl,ci=1.96*se,kd=kd,kpr=q['k'].mean(),surv=1-(q['d']>0).mean(),ok=ok,od=od,op=(ok/(ok+od) if ok+od else None),place=q['place'].mode()[0],places=dict(q['place'].value_counts(sort=True).head(3).iter_rows())))
    mx=max(r['pick'] for r in rows); 
    def pct(v,k): s=sorted(r[k] for r in rows); return sum(a<=v for a in s)/len(s)
    for r in rows: r['score']=round(100*(.4*(r['pick']/mx)**.5+.35*np.clip(.5+r['lift_adj']/.06,0,1)+.25*np.clip(.5+(r['kd']/kd0-1)/.6,0,1)))
    rows.sort(key=lambda r:-r['score']); out[f'{mp}|{side}']=dict(rounds=nr,base=base,kd0=kd0,pos=rows)
    asg.append(g.filter(pl.col('c')>=0).select('map_uid','real_round','slot','steamid','side','map_name','c'))
    print('##',mp,side,nr,round(base,3),round(kd0,2)); 
    for r in rows: print('  ',r['score'],r['c'],r['place'],(r['x'],r['y'],r['z']),'pick%.0f win%.1f±%.1f kd%.2f op%s'%(100*r['pick'],100*r['win'],100*r['ci'],r['kd'],round(r['op'],2) if r['op'] else None))
json.dump(out,open('data/positions.json','w')); pl.concat(asg).write_parquet('data/assign.parquet')
