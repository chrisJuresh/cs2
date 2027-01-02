"""Puts the numbers for each kind of buy on the site data: publish.py calls join() last.
Alone it brings an existing data.js up to date, without the pictures: python code/bybuy.py <site folder>"""
import json, math, os, re
ZN={'SnipersNest':'window','TopofMid':'top mid','CTSpawn':'CT spawn','TSpawn':'T spawn','BombsiteA':'A site','BombsiteB':'B site','PalaceInterior':'palace','PalaceAlley':'palace alley','TRamp':'A ramp','LongDog':'long dog','BackofA':'back of A','BackofB':'back of B','UnderA':'under A','LongA':'A long','ShortStairs':'short stairs','BPlatform':'B platform','APlatform':'A platform','ARamp':'A ramp','BRamp':'B ramp','TMain':'T main','TSideUpper':'upper T side','TSideLower':'lower T side','Hut':'hut'}
Z=lambda a:ZN.get(a) or re.sub(r'(?<=[a-z])(?=[A-Z])',' ',a).lower()
WITH=('held','two','either','group','alone','solo')
def held(W,h,bare,label):      # the name written for a spot in the same part of the round, close to this one
    at=[h[q] for q in 'xyz']; w=min((w for w in W if w['when']==h['when']),key=lambda w:math.dist(w['at'],at),default=None); 
    if w and math.dist(w['at'],at)<150: return w['name']
    bare.append(f"{label} dot {h['when']} {h['place']} {[round(v) for v in at]}"); return Z(h['place']).capitalize()
def totals(maps): return dict(games=sum(M['games'] for M in maps.values()),demos=sum(max(s['demos'] for s in M['sides'].values()) for M in maps.values()))
def join(maps,out=None):
    from usecount import recount; recount(maps)
    K='data/capture/pos_pick.json'; PICK=json.load(open(K)) if os.path.exists(K) else {}          # the real example a picture shows, when the first one hides the enemy
    B=json.load(open('data/buys.json')); T=json.load(open('data/together_buys.json')); TF=json.load(open('data/together.json')); P=json.load(open('data/positions2.json')); bare=[]
    read=lambda f: json.load(open(f)) if os.path.exists(f) else {}
    SM=read('data/capture/pos_smoke.json'); BEST=read('data/capture/results.json')          # pictures with the smoke or fire that is usually in view (smoke_examples.py, always_pick.py)
    for mk,M in maps.items():
        m=mk[3:]; L=json.load(open(f'data/links/{mk}.json')); N=json.load(open(f'data/names2/{m}.json',encoding='utf8'))['positions']; ids={l['id'] for l in M['lineups']}; has=lambda p:bool(out) and os.path.exists(out+p)
        def pics(e,f,o):
            if out: e['pics']=has(f"img/{m}/{f}-view.webp") and has(f"img/{m}/{f}-stand.webp"); e['clip']=has(f"clips/{m}/{f}-view.mp4")
            else: same=bool(o) and math.dist([o[k] for k in 'xyz'],[e[k] for k in 'xyz'])<1; e['pics'],e['clip']=same and o['pics'],same and o['clip']      # no folder to look in: keep what was known
        UP=read(f'data/always/{m}.json')
        for l in M['lineups']:
            l.pop('up',None)
            if l['id'] in UP and BEST.get(l['id'],{}).get('props'): l['up']=sorted({u['kind'] for u in UP[l['id']]['use']})
        for l in M['lineups']: v=B[mk]['lineups'].get(l['id'],{}); l['buy']={b:v[b] for b in('full','half','eco','pistol') if b in v}
        for sd,side in M['sides'].items():
            G=B[mk][sd]; before={p['c']:p for p in side.get('extra',[])}
            for b in('half','eco','pistol'): assert T.get(f'{mk}|{b}',{}).get(sd)==[[p['c'],p['n']] for p in G['buys'][b]['pos']],f'{mk} {b}: run together.py --buys {mk} again'
            def links(b): l=L[f'{b}|{sd}']; assert l.get('of')==sorted(p['c'] for p in G['buys'][b]['pos']),f'{mk} {b}: run links.py {mk} again'; return [q[:3] for q in l['links']]
            def num(p,b):
                p={k:v for k,v in p.items() if k!='best'}; p['sees']=[[Z(a),s] for a,s in p['sees'] if s>=.15][:2]; p['guns']=[g for g in p['guns'] if g[1]>=.05]; p['lineups']=[q for q in p['lineups'] if q['id'] in ids]
                p.update(TF.get(f"{mk}|{sd}|{p['c']}",{}) if b=='full' else T.get(f"{mk}|{b}|{sd}|{p['c']}",{}))
                if 'either' in p: here={q['c'] for q in G['buys'][b]['pos']}; p['either']=[c for c in p['either'] if c in here]
                return p
            now={p['c']:p for p in G['buys']['full']['pos']}; was={p['c']:p for p in side['pos']}; side['pos']=[]
            for o in P[f'{mk}|{sd}']['pos']:
                if o['c'] not in now: continue
                if o['c']<200 and (b:=was.get(o['c'])) and math.dist([b[k] for k in 'xyz'],[o[k] for k in 'xyz'])<200 and (w:=N.get(f"{sd}-{o['c']}")) and 'at' not in w: b.update(name=w['name'],role=w['role']); side['pos'].append(b); continue      # already on the site
                if x:=PICK.get(f"{m}|pos-{sd}-{o['c']}"): x=o['ex'][x]; o={**o,**{k:x[k] for k in('x','y','z','pitch','yaw')},'enemy':[x['ex'],x['ey'],x['ez'],x['eyaw']]}
                w=N.get(f"{sd}-{o['c']}"); at=o.get('at') or [o[k] for k in 'xyz']; f=f"pos-{sd}-{o['c']}"
                if not w or math.dist(w.get('at',at),at)>150: bare.append(f"{m} {sd}-{o['c']} {o['place']} {[round(v) for v in at]}"); w=dict(name=Z(o['place']).capitalize(),role='')
                f=f"pos-{sd}-{o['c']}"; p={k:o[k] for k in('c','x','y','z','pitch','yaw','enemy','place')}|dict(name=w['name'],role=w['role'],**({'hold':o['hold']} if o.get('hold') else {})); pics(p,f,was.get(o['c'],{})); side['pos'].append(p)
            for p in side['pos']: p.update(num(now[p['c']],'full'))
            side['rounds']=G['buys']['full']['rounds']; side['games']=G['buys']['full']['games']; side['base']=P[f'{mk}|{sd}']['base']; side['demos']=P[f'{mk}|{sd}']['demos']; side['links']=links('full'); side['extra']=[]
            was_={f"{sd}-{h['when']}-{h['x']}_{h['y']}":h.get('views',[]) for s in [side,*side.get('buys',{}).values()] for h in s.get('holds',[])}
            H=json.load(open(f'data/holds/{mk}.json')); W=json.load(open(f'data/holdnames/{mk}.json',encoding='utf8')); dots=lambda L:[{k:(round(v) if k in 'xyz' else v) for k,v in h.items() if k in('when','x','y','z','early','late','share')}|dict(name=held(W[sd],h,bare,f'{m} {sd}')) for h in L]; side['holds']=dots(H[sd]); other={b:dots(H['buys'][b][sd]['holds']) for b in('half','eco','pistol')}
            VW=f'data/holdviews/{mk}.json'; VW=json.load(open(VW)) if os.path.exists(VW) else {}          # the view usually held from each dot, for those with a picture (holdshots.py)
            for h in side['holds']+[h for v in other.values() for h in v]:
                k=f"{sd}-{h['when']}-{h['x']}_{h['y']}"; h['views']=[dict(yaw=round(v['me'][4],1),pitch=round(v['me'][3],1),share=round(v['share'],2),**({'smoke':len(v['smokes'])} if v['smokes'] else {})) for n,v in enumerate(VW.get(k,{}).get('views',[])) if has(f"img/{m}/hold-{k}-view{n+1 if n else ''}.webp")] if out else was_.get(k,[])
            if sd=='ct': side['roles']=json.load(open(f'data/roles/{mk}.json'))['spots']; assert all(p['c'] in map(int,side['roles']) for p in side['pos']),f'{mk}: run roles.py {mk} again'
            for e in G['extra']:
                if x:=PICK.get(f"{m}|pos-{sd}-{e['c']}"): x=e['ex'][x]; e={**e,**{k:x[k] for k in('x','y','z','pitch','yaw')},'enemy':[x['ex'],x['ey'],x['ez'],x['eyaw']]}
                w=N.get(f"{sd}-{e['c']}"); bare+=[] if w else [f"{m} {sd}-{e['c']}"]; assert not w or math.dist(w['seed'],e['seed'])<=190,f"{m} {sd}-{e['c']} is named {w['name']}, but it is another spot now"; e={k:v for k,v in e.items() if k not in('ex','t','dist','seed')}; f=f"pos-{sd}-{e['c']}"
                e.update({k:v for k,v in w.items() if k!='seed'} if w else dict(name=Z(e['place']).capitalize(),role=''))
                pics(e,f,before.get(e['c'],{}))
                side['extra'].append(e)
            for p in side['pos']+side['extra']:
                p.pop('up',None)
                if q:=SM.get(f"{m}|pos-{sd}-{p['c']}"): p.update(q)
                if 'up' in p: p['up']=sorted(set(p['up']))
            side['buys']={b:dict(rounds=v['rounds'],games=v['games'],base=v.get('base',side['base']),links=links(b),pos=[num(p,b) for p in v['pos']],holds=other[b]) for b,v in G['buys'].items() if b!='full'}
    return bare
def dump(D):
    r=lambda o:round(o,3) if isinstance(o,float) else {k:r(v) for k,v in o.items()} if isinstance(o,dict) else [r(v) for v in o] if isinstance(o,list) else o
    return 'window.OPENING_BOOK='+json.dumps(r(D),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+';\n'
if __name__=='__main__':
    import sys
    f=sys.argv[1].rstrip('/\\')+'/data.js'; s=open(f,encoding='utf8').read(); D=json.loads(s[s.index('=')+1:].rstrip().rstrip(';')); assert dump(D).replace('\r','')==s.replace('\r',''),'data.js would change by reading it'
    bare=join(D['maps']); D['totals'].update(totals(D['maps'])); s2=dump(D); open(f,'w',encoding='utf8',newline='\n').write(s2); print('KB',len(s)//1024,'to',len(s2)//1024,'without a name:',bare)
