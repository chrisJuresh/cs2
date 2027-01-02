"""Mark the full-buy spots whose clip shows an AWP, because that is what the players holding them often have (peeks.py decides, capture_pos.py films). The map then shows a small rifle next to the number.
On the CT side the rifle has the colours of the players who have the AWP there (awpwho.py): `awp` is then [[colour, share], ...], the one who has it most first. If one of them has no colour on the ring, because they are there too rarely, they get it. On the T side it is just true.
publish.py does this by itself. For a data.js that exists already, from F:/cs2-data: python code/awps.py <data.js>      it can be run again at any time."""
import json,os,sys
def mark(maps,peeks='data/capture/paths_peek.json',who='data/awpwho.json'):
    if not os.path.exists(peeks): raise SystemExit(f'{peeks} is missing: run this from F:/cs2-data')
    if not os.path.exists(who): raise SystemExit(f'{who} is missing: run awpwho.py')
    WHO=json.load(open(who)); want={k.split('@')[0] for k,v in json.load(open(peeks)).items() if v.get('gun')=='awp'}; seen=set()
    for m,M in maps.items():
        for sd,S in M['sides'].items():
            for p in S['pos']:
                k=f"{m.removeprefix('de_')}|pos-{sd}-{p['c']}"; p.pop('awp',None)
                if k not in want: continue
                p['awp']=True; seen.add(k); W=WHO.get(m,{}).get(str(p['c'])) if sd=='ct' else None
                if W:
                    ring=S['roles'][str(p['c'])]; n=sum(w for _,w,_ in W); p['awp']=[[j,round(w/n,2)] for j,w,_ in W]
                    for j,_,here in W:
                        if all(j!=i for i,_ in ring): ring.append([j,here])
    print('AWP spots',len(seen),'not on the site',sorted(want-seen))
if __name__=='__main__':
    f=sys.argv[1]; t=open(f,encoding='utf8').read(); i=t.index('{'); D,e=json.JSONDecoder().raw_decode(t,i); mark(D['maps'])
    open(f,'w',encoding='utf8',newline='\n').write(t[:i]+json.dumps(D,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+t[e:])
