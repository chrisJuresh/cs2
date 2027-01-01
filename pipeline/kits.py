"""What every player carried five seconds into each round: armour, main gun, pistol and grenades.
Usage (from F:/cs2-data): python code/kits.py <tar>...  ->  data/kits/<tar>.parquet"""
import polars as pl, tarfile, io, re, sys, os
GUN={**dict.fromkeys(['AK-47','M4A4','M4A1-S','AUG','SG 553'],'rifle'),**dict.fromkeys(['AWP','SCAR-20','G3SG1'],'awp'),**dict.fromkeys(['Galil AR','FAMAS','SSG 08'],'cheap rifle'),
     **dict.fromkeys(['MP9','MAC-10','MP7','MP5-SD','UMP-45','P90','PP-Bizon'],'smg'),**dict.fromkeys(['XM1014','MAG-7','Nova','Sawed-Off'],'shotgun'),**dict.fromkeys(['M249','Negev'],'lmg')}
NADE={'Smoke Grenade':'s','Flashbang':'f','High Explosive Grenade':'h','Molotov':'m','Incendiary Grenade':'m','Decoy Grenade':'d'}
PISTOL={'Glock-18','USP-S','P2000','P250','Desert Eagle','Dual Berettas','Five-SeveN','Tec-9','CZ75-Auto','CZ75 Auto','R8 Revolver'}
def one(key,tb,rb):
    fr=pl.read_parquet(io.BytesIO(rb)).select(rn=pl.col('round_num').cast(pl.Int32),fz=pl.col('freeze_end').cast(pl.Int32)).drop_nulls()
    want=pl.concat([fr.with_columns(tick=pl.col('fz')+d) for d in(320,0)])
    t=pl.scan_parquet(io.BytesIO(tb)).select('tick','steamid','inventory','armor','has_helmet','current_equip_value','health','side').join(want.lazy().select('rn','tick','fz'),on='tick',how='inner').collect().filter(pl.col('health')>0)
    t=t.sort('rn','steamid','tick',descending=[False,False,True]).unique(['rn','steamid'],keep='first',maintain_order=True); o=[]
    for r in t.iter_rows(named=True):
        v=r['inventory'] or []; g=[x for x in v if x in GUN]; p=[x for x in v if x in PISTOL]
        o.append((key,r['rn'],str(r['steamid']),r['side'],GUN[g[0]] if g else None,g[0] if g else None,p[0] if p else None,''.join(sorted(NADE[x] for x in v if x in NADE)),r['armor'],r['has_helmet'],r['current_equip_value'],[x for x in v if x not in GUN and x not in PISTOL and x not in NADE]))
    return o
def items(tar):
    cur=None;buf={}
    with tarfile.open(tar,'r|') as tf:
        for m in tf:
            g=re.search(r'/(\d{6,})/(m\d+(?:_p\d+)?_de_\w+|m\d+_de_\w+)/(ticks|rounds)\.parquet$',m.name)
            if not g: continue
            k=f'{g[1]}/{g[2]}'
            if k!=cur: cur,buf=k,{}
            buf[g[3]]=tf.extractfile(m).read()
            if len(buf)==2: yield k,buf['ticks'],buf['rounds']; buf={}
if __name__=='__main__':
    os.makedirs('data/kits',exist_ok=True)
    for tar in sys.argv[1:]:
        b=os.path.basename(tar)[:-4]; rows=[]; n=0
        if os.path.exists(f'data/kits/{b}.parquet'): continue
        for k,t,r in items(tar):
            try: rows+=one(k,t,r); n+=1
            except Exception as e: print('ERR',k,repr(e),flush=True)
        pl.DataFrame(rows,schema=['key','rn','steamid','side','kind','gun','pistol','nades','armor','helmet','equip','rest'],orient='row',infer_schema_length=None).write_parquet(f'data/kits/{b}.parquet'); print(b,'demos',n,'rows',len(rows),flush=True)
