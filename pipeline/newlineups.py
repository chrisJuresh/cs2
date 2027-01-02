"""Lineups pros repeat that the site does not have yet, counted on every chosen match.
A new one needs five different pros and LEAST of all rounds, and lands or starts somewhere no lineup on the site does (the same measure site.py counts throws with).
Usage (from F:/cs2-data): python code/newlineups.py <data.js> [maps]  ->  data/newlineups/<map>.json"""
import sys; sys.path.insert(0,'code')
import library as Q
from library import *
LEAST=.01
def throws(m):
    R=rounds().filter(pl.col('map_name')==m).with_columns(key=pl.col('part_path').str.extract(r'(\d{6,}/m\d+[^/]*_de_\w+)$'),rn=pl.col('part_round_num').cast(pl.Int64)).select('key','rn','map_uid','real_round').drop_nulls('key').unique(['key','rn'])
    fs=[f for f in sorted(glob.glob('data/throws_*.parquet')) if '_test' not in f]; d=pl.concat([pl.scan_parquet(f).filter(pl.col('key').str.ends_with(m)).collect() for f in fs],how='diagonal_relaxed')
    d=d.with_columns(steamid=pl.col('steamid').cast(pl.String),rn=pl.col('rn').cast(pl.Int64)).join(R,on=['key','rn']); eff=pl.col('pitch')-(90-pl.col('pitch').abs())/9
    d=d.with_columns(dz=pl.col('z0')-pl.col('pz')-64+22*(eff*np.pi/180).sin()).with_columns(crouch=(~pl.col('jump'))&(pl.col('dz')<-11),q=(pl.col('t')*4).round())
    return d.unique(['map_uid','real_round','steamid','type','q'])
def main(a):
    f,m=a; s=open(f,encoding='utf8').read(); OLD=json.loads(s[s.index('=')+1:].rstrip().rstrip(';'))['maps'][m]['lineups']; d=throws(m); os.makedirs('data/throws_by_map_all',exist_ok=True); d.write_parquet(f'data/throws_by_map_all/{m}.parquet')
    rd=Q.pl.read_parquet; Q.pl.read_parquet=lambda p,*x,**k: rd(p.replace('throws_by_map/','throws_by_map_all/'),*x,**k); L=[l for l in run(m)[1] if l['players']>=5]; Q.pl.read_parquet=rd
    R=rounds().filter(pl.col('map_name')==m); nr=R.select('map_uid','real_round').unique().height; U=pl.read_parquet(C+'utility.parquet').join(R.select('map_uid','real_round','winner_side'),on=['map_uid','real_round']).join(pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','steamid','side'),on=['map_uid','real_round','steamid']).drop_nulls(['x','y','z','x0','y0']); out=[]; olds=[]
    V_=lambda st,la,r:[st[0]/70,st[1]/70,la[0]/r,la[1]/r,la[2]/r*.8]
    for sd in('ct','t'):
        for ty,r in RAD.items():
            o=[l for l in OLD if l['side']==sd and l['type']==ty]; n=[l for l in L if l['side']==sd and l['type']==ty]; u=U.filter((pl.col('side')==sd)&(pl.col('type')==ty)); base=(R['winner_side']==sd).mean()
            if not n or not u.height: continue
            KO=np.array([V_(l['stand'],l['land'],r) for l in o]).reshape(-1,5); KN=np.array([V_(l['stand'],l['land'],r) for l in n])
            far=cKDTree(KO).query(KN)[0]>1.15 if len(KO) else np.ones(len(KN),bool); n=[l for l,x in zip(n,far) if x]; 
            K=np.array([*KO.tolist(),*[V_(l['stand'],l['land'],r) for l in n]]); dd,i=cKDTree(K).query(np.c_[u.select('x0','y0').to_numpy()/70,u.select('x','y').to_numpy()/r,u['z'].to_numpy()/r*.8].astype(float)); v=u.with_columns(li=pl.Series(np.where(dd<1.15,i,-1))).filter(pl.col('li')>=0).unique(['map_uid','real_round','li'])
            for (li,),x in v.group_by(['li']):
                q=dict(uses=x.height,share=x.height/nr,win=float((x['winner_side']==sd).mean()),base=base)
                if li<len(o): olds.append((o[li]['id'],o[li]['share'],q['share']))
                else: n[li-len(o)].update(q)
            out+=n
    out=sorted([l for l in out if l.get('share',0)>=LEAST/2],key=lambda l:-l['share']); os.makedirs('data/newlineups',exist_ok=True); json.dump(dict(rounds=nr,new=out,old=olds),open(f'data/newlineups/{m}.json','w'))
    c=lambda t:sum(l['share']>=t for l in out); print(m,'rounds',nr,'throws',d.height,'on the site',len(OLD),'new at 0.5/1/2/4%:',c(.005),c(.01),c(.02),c(.04),'| site ones now under 0.5%:',sum(s<.005 for _,_2,s in olds)+len(OLD)-len(olds),'| top',[(l['side'],l['type'],round(l['share'],3),[round(v) for v in l['stand'][:2]],[round(v) for v in l['land'][:2]]) for l in out[:3]],flush=True)
if __name__=='__main__':
    for m in sys.argv[2:] or sorted(ERA): main((sys.argv[1],m))
