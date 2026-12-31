"""Nearest game zone name for any point on a map."""
from common import *
from scipy.spatial import cKDTree
PLC=pl.scan_parquet(C+'positions.parquet').select('map_name','X','Y','Z','place').drop_nulls().collect()
def places(m):
    q=PLC.filter(pl.col('map_name')==m); q=q.sample(min(80000,q.height),seed=1); t=cKDTree(q.select('X','Y','Z').to_numpy()); n=q['place'].to_numpy()
    def f(P):
        _,i=t.query(P,k=15); o=[]
        for a in n[i]: u,c=np.unique(a,return_counts=True); o.append(str(u[c.argmax()]))
        return o
    return f
