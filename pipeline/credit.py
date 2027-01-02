"""Which lineup a real throw counts for. usecount.py, buys.py, holdstats.py, site.py and newlineups.py all count with it.
It is the same throw when the feet, the aim and the way it is thrown are close and it lands in the same place, as library.py means it. Of several lineups that fit, the closest one gets it.
Never judge by where the grenade leaves the hand: on a running jump throw that is some 60 units ahead of the feet, and many lineups are closer together than that."""
import sys; sys.path.insert(0,'code')
from common import *
from scipy.spatial import cKDTree
RAD={'smoke':130,'molotov':140,'flash':230,'he':190}
FEET,HIGH=60,40          # units between the feet and the lineup's own, across and up. library.py merges copies within 45
COLS=['map_uid','real_round','steamid','type','sx','sy','sz','pitch','yaw','jump','crouch','strength_v','x','y','z']
def throws(m):           # every throw on a map with its side, from the files newlineups.py makes
    side=pl.scan_parquet(C+'round_slots.parquet').select('map_uid','real_round','steamid','side').with_columns(pl.col('steamid').cast(pl.String)); d=pl.scan_parquet(f'data/throws_by_map_all/{m}.parquet').select(COLS).with_columns(pl.col('steamid').cast(pl.String)).drop_nulls(['sx','sy','sz','pitch','yaw','x','y','z'])
    return d.join(side,on=['map_uid','real_round','steamid']).collect()
def way(x,y,z,pitch,yaw,jump,button,crouch): yw=np.radians(yaw); return np.c_[x/14,y/14,z/20,pitch/1.2,np.cos(yw)*57.3/1.2,np.sin(yw)*57.3/1.2,jump*3.,button*3.,crouch*2.]      # the measure of library.py, without the running speed
def credit(T,L,kind):
    """T: throws of one side and kind. L: the lineups of that side and kind. The place in L of the lineup each throw counts for, or -1"""
    out=np.full(T.height,-1)
    if not L or not T.height: return out
    n=lambda c:T[c].to_numpy().astype(float); g=lambda f:np.array([f(l) for l in L],float); v=np.nan_to_num(n('strength_v'),nan=999.)
    F=way(n('sx'),n('sy'),n('sz'),n('pitch'),n('yaw'),n('jump'),np.where(v<320,2,np.where(v<560,1,0)),n('crouch')); E=np.c_[n('x'),n('y'),n('z')*.8]; Z=n('sz')
    at=g(lambda l:l['stand'][:3]); to=g(lambda l:l['land'][:3])*[1,1,.8]; G=way(*at.T,g(lambda l:l['pitch']),g(lambda l:l['yaw']),g(lambda l:bool(l['jump'])),g(lambda l:dict(left=0,both=1,right=2)[l['btn']]),g(lambda l:bool(l['crouch'])))
    best=np.full(len(F),np.inf); near=cKDTree(np.c_[n('sx'),n('sy')]).query_ball_point(at[:,:2],FEET)
    for i,k in enumerate(near):
        k=np.array(k,int)
        if not len(k): continue
        off=np.linalg.norm(E[k]-to[i],axis=1)/RAD[kind]; ok=(np.abs(Z[k]-at[i,2])<HIGH)&(off<1); k=k[ok]; d=np.linalg.norm(F[k]-G[i],axis=1)+off[ok]; b=d<best[k]; out[k[b]]=i; best[k[b]]=d[b]
    return out
