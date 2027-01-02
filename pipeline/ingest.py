"""One match in, everything the site's scripts need out: tracks, smokes, kits, throws and clean round tables. Reads the S-tier archives and the folders trim.py makes alike.
Usage (from the site folder): python code/ingest.py <name> <tar or trim folder>...  ->  data/{frames,smokes,tracks,kits}/<name>.parquet, data/throws_<name>.parquet and data/new/<name>/{rounds,round_slots,events,positions,maps}.parquet
The frames, kits and throws come from the same functions as before (frames.py, tracks.py, kits.py, extract.py), so old and new matches are treated the same.
A round counts when five living players stand on each side at the end of the freeze. data/new is only used for matches the published tables lack; check_ingest.py compares it with them."""
import sys; sys.path.insert(0,'code')
import polars as pl, tarfile, io, os, re, json
from concurrent.futures import ProcessPoolExecutor
from collections import deque
import frames, tracks, kits, extract
NEED=('ticks','rounds','smokes','grenades','kills'); KEY=re.compile(r'(\d{6,})/(m\d+(?:_p\d+)?_de_\w+)/(\w+)\.parquet$')
ONLY=os.environ.get('MAPS','').split()      # when set, only these maps are read from an archive
def items(src):
    if os.path.isdir(src):
        k='/'.join(src.rstrip('/').split('/')[-2:]); yield k,{n:open(f'{src}/{n}.parquet','rb').read() for n in NEED}; return
    cur,buf=None,{}
    with tarfile.open(src,'r|') as tf:
        for m in tf:
            g=KEY.search(m.name)
            if not g or g[3] not in NEED: continue
            if ONLY and not any(g[2].endswith(o) for o in ONLY): continue
            k=f'{g[1]}/{g[2]}'
            if k!=cur: cur,buf=k,{}
            buf[g[3]]=tf.extractfile(m).read()
            if len(buf)==len(NEED): yield k,buf; buf={}
def clean(key,b):
    mid,mf=key.split('/'); mp=mf[mf.index('de_'):]; part=re.search(r'_p(\d+)_',mf); uid=f"{mid}_{mp}"; I=pl.Int64
    R=pl.read_parquet(io.BytesIO(b['rounds']))
    if 'bomb_plant' not in R.columns: R=R.with_columns(bomb_plant=pl.lit(None,pl.Float64),bomb_site=pl.lit('not_planted'))      # a match without a single plant
    R=R.select(rn=pl.col('round_num').cast(I),start=pl.col('start').cast(I),freeze_end=pl.col('freeze_end').cast(I),end=pl.col('end').cast(I),winner_side=pl.col('winner'),reason='reason',bomb_plant=pl.col('bomb_plant').cast(pl.Float64),bomb_site='bomb_site').drop_nulls(['freeze_end','end']).sort('rn')
    T=pl.read_parquet(io.BytesIO(b['ticks']),columns=['tick','steamid','side','X','Y','Z','place','health','armor','has_helmet','has_defuser','current_equip_value','round_num']).rename({'round_num':'rn'}).with_columns(pl.col('rn').cast(I),pl.col('tick').cast(I),pl.col('steamid').cast(pl.String))
    at=T.join(R.select('rn','freeze_end'),on='rn'); S=at.filter((pl.col('tick')==pl.col('freeze_end')+DT)&(pl.col('health')>0)&pl.col('side').is_in(['ct','t'])).unique(['rn','steamid']); n=S.group_by('rn').agg(ct_n=(pl.col('side')=='ct').sum().cast(I),t_n=(pl.col('side')=='t').sum().cast(I),ct_eq=pl.col('current_equip_value').cast(pl.Float64).filter(pl.col('side')=='ct').mean(),t_eq=pl.col('current_equip_value').cast(pl.Float64).filter(pl.col('side')=='t').mean())
    R=R.join(n,on='rn').filter((pl.col('ct_n')==5)&(pl.col('t_n')==5)).sort('rn'); 
    if not R.height: return None
    S=S.join(R.select('rn'),on='rn',how='semi'); sets={r:(frozenset(g.filter(pl.col('side')=='ct')['steamid']),frozenset(g.filter(pl.col('side')=='t')['steamid'])) for (r,),g in S.group_by(['rn'])}
    A=set(sets[R['rn'][0]][0]); ct1=[len(sets[r][0]&A)>=3 for r in R['rn']]; roster={1:set(),2:set()}
    for r,c in zip(R['rn'],ct1): roster[1]|=sets[r][0 if c else 1]; roster[2]|=sets[r][1 if c else 0]; A|=roster[1]
    both=roster[1]&roster[2]; slot={s:i+(0 if t==1 else 5) for t in(1,2) for i,s in enumerate(sorted(roster[t]))} if max(map(len,roster.values()))==5 and not both else None
    R=R.with_columns(ct_team=pl.Series([1 if c else 2 for c in ct1],dtype=I),real_round=pl.col('rn')+(100*(int(part[1])-1) if part else 0),pistol=(pl.col('ct_eq')<1250)&(pl.col('t_eq')<1250)).with_columns(winner_team=pl.when((pl.col('winner_side')=='ct')==(pl.col('ct_team')==1)).then(1.).otherwise(2.))
    w=[(R['winner_team']==t).sum() for t in(1,2)]; ok=slot is not None and max(w)>=10 and R.height>=(10 if part else 13)
    M=dict(map_uid=uid,match_id=mid,map_name=mp,n_rounds_real=R.height,score1=int(w[0]),score2=int(w[1]),roster1=','.join(sorted(roster[1])),roster2=','.join(sorted(roster[2])),ok=ok,why='' if ok else ('players changed' if slot is None else 'too short'),key=key)
    if slot is None: return dict(maps=pl.DataFrame([M]))
    at_=lambda c:pl.col(c).cast(pl.String).replace_strict(slot,default=-1,return_dtype=I)
    SL=S.join(R.select('rn','real_round','ct_team'),on='rn').select(map_uid=pl.lit(uid),real_round='real_round',slot=at_('steamid'),steamid='steamid',team=pl.when((pl.col('side')=='ct')==(pl.col('ct_team')==1)).then(1).otherwise(2).cast(I),side='side',equip=pl.col('current_equip_value').cast(I),armor=pl.col('armor').cast(I),helmet='has_helmet',defuser='has_defuser').sort('real_round','slot')
    K=pl.read_parquet(io.BytesIO(b['kills']),columns=['round_num','tick','attacker_steamid','victim_steamid','weapon']).with_columns(rn=pl.col('round_num').cast(I),tick=pl.col('tick').cast(I)).join(R.select('rn','real_round','freeze_end','end'),on='rn')
    sid=lambda c:pl.col(c).cast(pl.UInt64,strict=False)
    K=K.select(type=pl.lit('kill'),a_slot=at_('attacker_steamid') if K['attacker_steamid'].dtype!=pl.Float64 else near(K['attacker_steamid'],slot),v_slot=at_('victim_steamid'),weapon='weapon',map_uid=pl.lit(uid),real_round='real_round',time=(pl.col('tick')-pl.col('freeze_end'))/64,post_end=pl.col('tick')>pl.col('end'),site=pl.lit(None,pl.String))
    e=lambda t,tick,site:R.filter(pl.col(tick).is_not_null()).select(type=pl.lit(t),a_slot=pl.lit(-1,I),v_slot=pl.lit(-1,I),weapon=pl.lit(None,pl.String),map_uid=pl.lit(uid),real_round='real_round',time=(pl.col(tick)-pl.col('freeze_end'))/64,post_end=pl.lit(False),site=site)
    E=pl.concat([K,e('plant','bomb_plant',pl.col('bomb_site').str.slice(-1).str.to_uppercase()),e('end','end',pl.lit(None,pl.String))]).sort('real_round','time')
    P=at.join(R.select('rn','real_round','ct_team'),on='rn').with_columns(t=(pl.col('tick')-pl.col('freeze_end'))/64).filter(pl.col('t').is_in([5.,10.,15.,20.,30.,40.,55.,70.]))
    P=P.select(steamid='steamid',side='side',X='X',Y='Y',Z='Z',place='place',map_uid=pl.lit(uid),real_round='real_round',t=pl.col('t').cast(I),alive=pl.col('health')>0,team=pl.when((pl.col('side')=='ct')==(pl.col('ct_team')==1)).then(1).otherwise(2).cast(I),map_name=pl.lit(mp))
    R=R.select(map_uid=pl.lit(uid),real_round='real_round',part_path=pl.lit(key),part_round_num='rn',start='start',freeze_end='freeze_end',end='end',winner_side='winner_side',winner_team='winner_team',ct_team='ct_team',reason='reason',bomb_plant='bomb_plant',bomb_site='bomb_site',ct_n='ct_n',t_n='t_n',ct_eq='ct_eq',t_eq='t_eq',pistol='pistol')
    return dict(rounds=R,round_slots=SL,events=E,positions=P,maps=pl.DataFrame([M]))
DT=int(os.environ.get('DT','0'))
def near(s,slot):      # steam numbers that went through a float lost their last digits
    k=[int(x) for x in slot]; v=list(slot.values()); return pl.Series([-1 if x is None or x!=x else next((b for a,b in zip(k,v) if abs(a-x)<64),-1) for x in s],dtype=pl.Int64)
def one(a):
    key,b=a; o={}; err=[]
    def go(n,f):
        try: o[n]=f()
        except Exception as e: err.append(f'{n}: {e!r}'[:200])
    def fr(): _,t,s,e=frames.one((key,b['ticks'],b['rounds'],b['smokes'])); assert e is None,e; o['smokes']=s; return t
    def tr(): _,t,e=tracks.one((key,b['ticks'],b['rounds'],None))[:3]; assert e is None,e; return t
    def th(): _,r,e=extract.one((key,b['grenades'],b['ticks'],b['rounds'])); assert e is None,e; return r
    go('frames',fr); go('tracks',tr); go('kits',lambda:kits.one(key,b['ticks'],b['rounds'])); go('throws',th); go('clean',lambda:clean(key,b)); return key,o,err
if __name__=='__main__':
    name,src=sys.argv[1],sys.argv[2:]; O={k:[] for k in('frames','smokes','tracks','kits','throws')}; N={}; cnt=0; bad=0
    for d in('frames','smokes','tracks','kits',f'new/{name}'): os.makedirs('data/'+d,exist_ok=True)
    def take(f):
        global cnt,bad
        k,o,err=f.result(); cnt+=1
        for e in err: bad+=1; print('ERR',k,e,flush=True)
        for n in O:
            if n in o: O[n].append(o[n]) if n in('frames','smokes','tracks') else O[n].extend(o[n])
        for n,d in (o.get('clean') or {}).items(): N.setdefault(n,[]).append(d)
    with ProcessPoolExecutor(int(os.environ.get('NW','6'))) as ex:
        q=deque()
        for s in src:
            for it in items(s):
                q.append(ex.submit(one,it))
                if len(q)>int(os.environ.get('NW','6'))+2: take(q.popleft())
        while q: take(q.popleft())
    pl.concat(O['frames']).sort('key','rn','f').write_parquet(f'data/frames/{name}.parquet'); pl.concat(O['smokes'],how='vertical_relaxed').write_parquet(f'data/smokes/{name}.parquet'); pl.concat(O['tracks']).sort('key','rn','f','steamid').write_parquet(f'data/tracks/{name}.parquet')
    pl.DataFrame(O['kits'],schema=['key','rn','steamid','side','kind','gun','pistol','nades','armor','helmet','equip','rest'],orient='row',infer_schema_length=None).write_parquet(f'data/kits/{name}.parquet')
    pl.DataFrame(O['throws'],schema=extract.COL,orient='row',infer_schema_length=None).write_parquet(f'data/throws_{name}.parquet')
    for n,v in N.items(): pl.concat(v,how='diagonal_relaxed').write_parquet(f'data/new/{name}/{n}.parquet')
    print(name,'matches',cnt,'errors',bad,flush=True)
