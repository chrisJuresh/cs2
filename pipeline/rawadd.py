"""rawthrows.py for lineups that are not on the site yet, in two halves: which real throws to read (where every throws file is), then reading them (where the raw archives are).
Usage: python code/rawadd.py pick <add_site3.json> <want.json>     |     python code/rawadd.py tar <want.json> <archive name> <folder>     |     python code/rawadd.py join <want.json> <folder> <out.json>"""
import sys; sys.path.insert(0,'code')
import json,glob,os,collections
import rawthrows as Q
from rawthrows import pl
if __name__=='__main__':
    if sys.argv[1]=='pick':
        D=json.load(open(sys.argv[2])); A=pl.concat([pl.read_parquet(f).with_columns(tar=pl.lit(os.path.basename(f)[9:-8]),steamid=pl.col('steamid').cast(pl.String)) for f in sorted(glob.glob('data/throws_s_*.parquet'))],how='diagonal_relaxed').with_columns(m=pl.col('key').str.extract(r'(de_\w+)$')); W={}; few=collections.Counter(); none=[]
        for m,M in D.items():
            G={k:g for k,g in A.filter(pl.col('m')==m).group_by('type','side')}
            for l in M['lineups']:
                q=G[l['type'],l['side']].with_columns(ds=((pl.col('stx')-l['stand'][0])**2+(pl.col('sty')-l['stand'][1])**2).sqrt(),dl=((pl.col('x')-l['land'][0])**2+(pl.col('y')-l['land'][1])**2+(pl.col('z')-l['land'][2])**2).sqrt(),dy=((pl.col('yaw')-l['yaw']+180)%360-180).abs(),own=(pl.col('key')==l['key'])&(pl.col('rn')==l['rn'])&(pl.col('steamid')==str(l['steamid'])))
                q=q.filter(pl.col('own')&(pl.col('dl')<5)|(pl.col('ds')<45)&(pl.col('dl')<90)&(pl.col('dy')<6)&((pl.col('pitch')-l['pitch']).abs()<6)).with_columns(sc=pl.col('ds')+pl.col('dl')*.5+pl.col('dy')*8+(pl.col('pitch')-l['pitch']).abs()*8-pl.col('own')*1000).sort('sc').unique('steamid',keep='first',maintain_order=True).head(Q.PER)
                few[q.height]+=1
                if not q.height: none.append(l['id'])
                for r in q.iter_rows(named=True): W.setdefault(r['tar'],{}).setdefault(r['key'],[]).append((l['id'],bool(r['own']),str(r['steamid']),r['rn'],r['x0'],r['y0'],r['z0'],l['type']))
        json.dump(W,open(sys.argv[3],'w')); print('archives',len(W),'matches',sum(map(len,W.values())),'throws',sum(len(x) for v in W.values() for x in v.values()),'real throws per lineup',sorted(few.items()),'none',none)
    elif sys.argv[1]=='tar':          # one archive: read <want.json> <archive name> <folder>
        W=json.load(open(sys.argv[2])); t=sys.argv[3]; R=Q.one((t,W[t]))[1]; f=f'{sys.argv[4]}/{t}.json'; json.dump(R,open(f+'.part','w')); os.replace(f+'.part',f)
    else:          # join <folder> <out.json>
        out=collections.defaultdict(list); W=json.load(open(sys.argv[2])); lost=0
        for t in sorted(W):
            for i,own,s,k,rn,d in json.load(open(f'{sys.argv[3]}/{t}.json')):
                if not d: lost+=1; continue
                u=f'{k}/{rn}'; u+='' if all(x['k']!=u for x in out[i]) else '/'+s; out[i].append(dict(own=own,who=len({x['k'] for x in out[i]}),k=u,**d))
        for v in out.values(): v.sort(key=lambda d:not d['own'])
        json.dump(out,open(sys.argv[4]+'.part','w')); os.replace(sys.argv[4]+'.part',sys.argv[4]); print('lineups',len(out),'throws',sum(map(len,out.values())),'not found',lost)
