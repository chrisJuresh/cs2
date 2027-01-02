"""The numbers behind every small dot, as buys.py counts them for a numbered position: rounds won, kills, survival, guns and grenades.
holds.py calls it. A numbered position counts from the first enemy on; a dot has none, so it counts from the moment the player starts to hold it until the round ends.
fk, fd: kills by a player while on the dot, and deaths on it. t25, t75: when they get there, in seconds into the round, or after the plant for the dots of a site.
mates: how often a T who waits there before the plant is alone, with one teammate, or with two or more, once he has been there for three seconds.
What they throw is matched to the lineups of data/site3.json, or of the site itself with SITE=<data.js>."""
import os, json, glob, math
from common import *
import buys
from buys import fits
REACH=250; W=np.array([1,1,1.6],np.float32)      # as in holds.py and links.py
EV=pl.read_parquet(C+'events.parquet',columns=['type','post_end','map_uid','real_round','a_slot','v_slot','time']).filter((pl.col('type')=='kill')&~pl.col('post_end')).select('map_uid','real_round','a_slot','v_slot',pl.col('time').cast(pl.Float64))
SL=pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','slot','steamid').with_columns(pl.col('steamid').cast(pl.String))
KIT=pl.concat([pl.read_parquet(f,columns=['key','rn','steamid','kind','armor','equip']) for f in sorted(glob.glob('data/kits/*.parquet'))],how='vertical_relaxed').with_columns(pl.col('rn').cast(pl.Int32)).unique(['key','rn','steamid'],keep='first',maintain_order=True)
WHO=[]                                           # every player on every dot, for throws()
def add(dots,b,sd,B,meta,win):
    """B: rounds x half seconds x 10 players, as links.load gives it"""
    if not dots: return
    o=0 if sd=='ct' else 5; rows=[]
    for c,h in enumerate(dots):
        w=h.pop('_who'); ok=h.pop('_of'); start=h.pop('_from',None); first={}
        for r,p,f in w.tolist(): first[r,p]=min(f,first.get((r,p),999))
        if h['when']=='wait' and (v:=mates([near((B[r,f+6,5:,:3],B[r,f+6,5:,3]>0),p) for (r,p),f in first.items()])): h['mates']=v
        R=np.unique(w[:,0]); base=float((win[ok]==sd).mean()); h.update(win=float((win[R]==sd).mean()),base=base,of=len(R),ci=1.96*math.sqrt(base*(1-base)/len(R)))
        rows+=[(c,r,p+o,meta[r]['map_uid'],meta[r]['real_round'],meta[r]['key'],meta[r]['rn'],str(meta[r]['ids'][p+o]),f/2,(f-(start[r] if start is not None else 0))/2) for (r,p),f in sorted(first.items())]
    d=pl.DataFrame(rows,schema=dict(c=pl.Int64,r=pl.Int64,j=pl.Int64,map_uid=SL.schema['map_uid'],real_round=SL.schema['real_round'],key=pl.String,rn=pl.Int32,steamid=pl.String,t=pl.Float64,at=pl.Float64),orient='row')
    d=d.join(SL,on=['map_uid','real_round','steamid']).join(KIT,on=['key','rn','steamid'],how='left'); assert d.height==len(rows),(b,sd,d.height,len(rows),'players without a slot')
    d=d.filter(pl.Series([fits(k,a or 0,e,b) for k,a,e in d.select('kind','armor','equip').iter_rows()])).with_row_index('i'); P=np.array([[h[q] for q in 'xyz'] for h in dots],np.float32)
    for a,col in(('k','a_slot'),('d','v_slot')):
        q=d.select('i','c','r','j','map_uid','real_round','slot','t').join(EV.rename({col:'slot'}),on=['map_uid','real_round','slot']).filter(pl.col('time')>=pl.col('t')-.3); r,j,c=[q[x].to_numpy() for x in('r','j','c')]; f=np.minimum(q['time'].to_numpy()*2,B.shape[1]-1).astype(int)
        f=np.where((B[r,f,j,3]<=0)&(f>0),f-1,f); on=(B[r,f,j,3]>0)&(np.linalg.norm((B[r,f,j,:3]-P[c])*W,axis=1)<=REACH)      # a dead player has no place: the half second before
        d=d.join(q.with_columns(on=pl.Series(on)).group_by('i').agg(pl.len().alias(a),pl.col('on').sum().alias(a+'on')),on='i',how='left')
    d=d.with_columns(pl.col('k','kon','d','don').fill_null(0)); kind=[h['when'] for h in dots]; d=d.with_columns(when=pl.col('c').replace_strict(dict(enumerate(kind)),return_dtype=pl.String))
    for c,h in enumerate(dots):
        q=d.filter(pl.col('c')==c); same=d.filter(pl.col('when')==h['when']); kd0=same['k'].sum()/max(1,same['d'].sum()); n=max(1,q.height)
        g=q.filter(pl.col('armor').is_not_null()).select(pl.col('kind').fill_null('pistol')).to_series().value_counts().sort('count','kind',descending=[True,False]); gn=max(1,g['count'].sum())
        h.update(n_player=q.height,kills=int(q['k'].sum()),kd=float((q['k'].sum()+20*kd0)/(q['d'].sum()+20)),surv=1-int((q['d']>0).sum())/n,fk=int(q['kon'].sum()),fd=int((q['don']>0).sum()),t25=q['at'].quantile(.25),t75=q['at'].quantile(.75),guns=[[a,round(k/gn,3)] for a,k in g.iter_rows() if k/gn>=.05])
    WHO.append(d.select('map_uid','real_round','steamid','c',pl.lit(sd).alias('side'),pl.lit(b).alias('buy')))
def throws(mk,out):
    """what they throw in those rounds, matched to the site's lineups as buys.py does it"""
    f=os.environ.get('SITE','data/site3.json'); s=open(f,encoding='utf8').read(); L=(json.loads(s[s.index('=')+1:].rstrip().rstrip(';'))['maps'] if f.endswith('.js') else json.loads(s))[mk]['lineups']
    buys.SITE={mk:dict(lineups=L)}; dots=lambda sd,b: out[sd] if b=='full' else out['buys'][b][sd]['holds']
    fake={sd:dict(buys={b:dict(pos=[dict(c=c,n_player=max(1,h['n_player'])) for c,h in enumerate(dots(sd,b))]) for b in('full','half','eco','pistol')}) for sd in('ct','t')}
    buys.lineups(mk,buys.classes(rounds()),pl.concat(WHO),fake); WHO.clear()
    for sd,v in fake.items():
        for b,w in v['buys'].items():
            for h,p in zip(dots(sd,b),w['pos']): h['lineups']=p['lineups']
