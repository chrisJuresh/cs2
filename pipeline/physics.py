"""Independent check: does the recovered aim predict the grenade's real launch direction?"""
import polars as pl,numpy as np,glob
d=pl.concat([pl.read_parquet(f) for f in glob.glob('data/throws_*.parquet')]).filter(~pl.col('jump')&(pl.col('ground_speed')<3)&(pl.col('strength_v')>600))
p=np.array(d['path'].to_list(),dtype=object); a=np.array([q[:6] for q in p if len(q)>=6],float); d=d.filter(pl.col('path').list.len()>=6)
v=a[:,3:]-a[:,:3]; t=6/64; v[:,2]+=.5*320*t*t
yaw=np.degrees(np.arctan2(v[:,1],v[:,0])); pit=-np.degrees(np.arctan2(v[:,2],np.hypot(v[:,0],v[:,1])))
P=d['pitch'].to_numpy(); eff=P-(90-np.abs(P))/9; dy=np.abs((yaw-d['yaw'].to_numpy()+180)%360-180); dp=np.abs(pit-eff)
print('throws',len(d),'yaw err median %.2f p95 %.2f'%(np.median(dy),np.quantile(dy,.95)),'pitch err median %.2f p95 %.2f'%(np.median(dp),np.quantile(dp,.95)))
