"""Mark the full-buy spots whose clip shows an AWP, because that is what the players holding them often have (peeks.py decides, capture_pos.py films). The map then shows a small rifle next to the number.
publish.py does this by itself. For a data.js that exists already, from F:/cs2-data: python code/awps.py <data.js>      it can be run again at any time."""
import json,os,sys
def mark(maps,peeks='data/capture/paths_peek.json'):
    if not os.path.exists(peeks): raise SystemExit(f'{peeks} is missing: run this from F:/cs2-data')
    want={k.split('@')[0] for k,v in json.load(open(peeks)).items() if v.get('gun')=='awp'}; seen=set()
    for m,M in maps.items():
        for sd,S in M['sides'].items():
            for p in S['pos']:
                k=f"{m.removeprefix('de_')}|pos-{sd}-{p['c']}"; p.pop('awp',None)
                if k in want: p['awp']=True; seen.add(k)
    print('AWP spots',len(seen),'not on the site',sorted(want-seen))
if __name__=='__main__':
    f=sys.argv[1]; t=open(f,encoding='utf8').read(); i=t.index('{'); D,e=json.JSONDecoder().raw_decode(t,i); mark(D['maps'])
    open(f,'w',encoding='utf8',newline='\n').write(t[:i]+json.dumps(D,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+t[e:])
