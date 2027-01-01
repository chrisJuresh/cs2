"""Puts the numbers for each kind of buy on the site data: publish.py calls join() last.
Alone it brings an existing data.js up to date, without the pictures: python code/bybuy.py <site folder>"""
import json, os, re
ZN={'SnipersNest':'window','TopofMid':'top mid','CTSpawn':'CT spawn','TSpawn':'T spawn','BombsiteA':'A site','BombsiteB':'B site','PalaceInterior':'palace','PalaceAlley':'palace alley','TRamp':'A ramp','LongDog':'long dog','BackofA':'back of A','BackofB':'back of B','UnderA':'under A','LongA':'A long','ShortStairs':'short stairs','BPlatform':'B platform','APlatform':'A platform','ARamp':'A ramp','BRamp':'B ramp','TMain':'T main','TSideUpper':'upper T side','TSideLower':'lower T side','Hut':'hut'}
Z=lambda a:ZN.get(a) or re.sub(r'(?<=[a-z])(?=[A-Z])',' ',a).lower()
WITH=('held','two','either','group','alone','solo')
def join(maps,out=None):
    B=json.load(open('data/buys.json')); T=json.load(open('data/together_buys.json')); bare=[]
    for mk,M in maps.items():
        m=mk[3:]; N=json.load(open(f'data/names2/{m}.json',encoding='utf8'))['positions']; ids={l['id'] for l in M['lineups']}; has=lambda p:bool(out) and os.path.exists(out+p)
        for l in M['lineups']: l['buy']={b:v for b,v in B[mk]['lineups'].get(l['id'],{}).items()}
        for sd,side in M['sides'].items():
            G=B[mk][sd]
            def num(p,b):
                p={k:v for k,v in p.items() if k!='score'}; p['sees']=[[Z(a),s] for a,s in p['sees'] if s>=.15][:2]; p['guns']=[g for g in p['guns'] if g[1]>=.05]; p['lineups']=[q for q in p['lineups'] if q['id'] in ids]
                if b!='full': p.update(T.get(f"{mk}|{b}|{sd}|{p['c']}",{}))
                if 'either' in p: here={q['c'] for q in G['buys'][b]['pos']}; p['either']=[c for c in p['either'] if c in here]
                return p
            now={p['c']:p for p in G['buys']['full']['pos']}
            for p in side['pos']: p.update(num(now[p['c']],'full'))
            side['rounds']=G['buys']['full']['rounds']; side['games']=G['buys']['full']['games']; side['extra']=[]
            for e in G['extra']:
                w=N.get(f"{sd}-{e['c']}"); bare+=[] if w else [f"{m} {sd}-{e['c']}"]; e={k:v for k,v in e.items() if k not in('ex','t','dist')}; f=f"pos-{sd}-{e['c']}"
                e.update(w or dict(name=Z(e['place']).capitalize(),role='')); e['pics']=has(f"img/{m}/{f}-view.webp") and has(f"img/{m}/{f}-stand.webp"); e['clip']=has(f"clips/{m}/{f}-view.mp4"); side['extra'].append(e)
            side['buys']={b:dict(rounds=v['rounds'],games=v['games'],base=v.get('base',side['base']),pos=[num(p,b) for p in v['pos']]) for b,v in G['buys'].items() if b!='full'}
    return bare
def dump(D):
    r=lambda o:round(o,3) if isinstance(o,float) else {k:r(v) for k,v in o.items()} if isinstance(o,dict) else [r(v) for v in o] if isinstance(o,list) else o
    return 'window.OPENING_BOOK='+json.dumps(r(D),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+';\n'
if __name__=='__main__':
    import sys
    f=sys.argv[1].rstrip('/\\')+'/data.js'; s=open(f,encoding='utf8').read(); D=json.loads(s[s.index('=')+1:].rstrip().rstrip(';')); assert dump(D).replace('\r','')==s.replace('\r',''),'data.js would change by reading it'
    bare=join(D['maps']); s2=dump(D); open(f,'w',encoding='utf8',newline='\n').write(s2); print('KB',len(s)//1024,'to',len(s2)//1024,'without a name:',bare)
