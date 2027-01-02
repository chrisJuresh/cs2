"""Count every lineup of a built data.js on all matches, by the throw most pros make (site3.json), not the one that was filmed: uses, rounds won and each kind of buy. Positions and dots stay as they are.
Usage (from F:/cs2-data), after keepsides.py: python code/countlineups.py <data.js>     prints the lineups whose count moved most"""
import sys,json; sys.path.insert(0,'code')
import polars as pl, buys
from usecount import recount
from buys import *
from bybuy import dump
if __name__=='__main__':
    f=sys.argv[1]; s=open(f,encoding='utf8').read(); D=json.loads(s[s.index('=')+1:].rstrip().rstrip(';')); maps=D['maps']; was={l['id']:l.get('uses') for M in maps.values() for l in M['lineups']}; head={m:{k:M[k] for k in('games','rounds','events','first','last')} for m,M in maps.items()}
    recount(maps)
    for m,M in maps.items():
        for k,v in head[m].items():
            if M[k]!=v: print(m,k,v,'->',M[k])
    S=json.load(open('data/site3.json')); on={l['id'] for M in maps.values() for l in M['lineups']}; buys.SITE={m:dict(lineups=[l for l in S[m]['lineups'] if l['id'] in on]) for m in maps}          # by the throw most pros make, like usecount.py
    A=pl.read_parquet('data/assign_buys.parquet'); C1=classes(rounds())
    for m,M in maps.items():
        a=pl.read_parquet(f'data/buys/{m}.parquet'); got=buys.lineups(m,C1,a,json.load(open(f'data/buys/{m}.json')))
        for l in M['lineups']: v=got.get(l['id'],{}); l['buy']={b:v[b] for b in('full','half','eco','pistol') if b in v}
        print(m,'counted',flush=True)
    open(f,'w',encoding='utf8',newline='\n').write(dump(D))
