import polars as pl, numpy as np
# current pool uses 2026 S-tier events; retired maps use the last season they were in the pro pool
ERA={'de_ancient':(46,65),'de_anubis':(46,65),'de_cache':(58,65),'de_dust2':(46,65),'de_inferno':(46,65),'de_mirage':(46,65),'de_nuke':(46,65),'de_overpass':(46,57),'de_train':(26,45),'de_vertigo':(7,24)}
C='data/clean/'
def rounds():
    r=pl.read_parquet(C+'rounds.parquet'); m=pl.read_parquet(C+'maps.parquet').select('map_uid','map_name','event_id','event_name','match_id')
    r=r.join(m,on='map_uid').with_columns(ev=pl.col('event_id').str.slice(1).cast(int))
    e=pl.DataFrame([(k,a,b) for k,(a,b) in ERA.items()],schema=['map_name','lo','hi'],orient='row')
    return r.join(e,on='map_name').filter(pl.col('ev').is_between(pl.col('lo'),pl.col('hi')))
def full(r): return r.filter((pl.col('ct_eq')>=4000)&(pl.col('t_eq')>=3700)&(~pl.col('pistol'))&(pl.col('ct_n')==5)&(pl.col('t_n')==5))
