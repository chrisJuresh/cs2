import polars as pl, numpy as np, os
# current pool uses 2026 S-tier events; retired maps use the last season they were in the pro pool
# Seasons are in when pros stand in the same places as in the newest ones: the shares of players per 250-unit square differ no more than two random halves of the newest seasons do.
# That holds from E35 (June 2025) for the maps that never left the pool. 66 and up: matches newer than the published set
ERA={'de_ancient':(35,99),'de_anubis':(46,99),'de_cache':(58,99),'de_dust2':(35,99),'de_inferno':(35,99),'de_mirage':(35,99),'de_nuke':(35,99),'de_overpass':(35,99),'de_train':(25,99),'de_vertigo':(1,24)}
SPOT=.07      # a numbered position is where first contacts come in at least this share of the rounds. No limit on how many
C='data/all/' if os.path.exists('data/all/maps.parquet') else 'data/clean/'      # all_tables.py adds the matches the published set lacks
def rounds():
    r=pl.read_parquet(C+'rounds.parquet'); m=pl.read_parquet(C+'maps.parquet').select('map_uid','map_name','event_id','event_name','match_id')
    r=r.join(m,on='map_uid').with_columns(ev=pl.col('event_id').str.slice(1).cast(int))
    e=pl.DataFrame([(k,a,b) for k,(a,b) in ERA.items()],schema=['map_name','lo','hi'],orient='row')
    return r.join(e,on='map_name').filter(pl.col('ev').is_between(pl.col('lo'),pl.col('hi')))
def full(r): return r.filter((pl.col('ct_eq')>=4000)&(pl.col('t_eq')>=3700)&(~pl.col('pistol'))&(pl.col('ct_n')==5)&(pl.col('t_n')==5))
