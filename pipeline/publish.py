"""Join numbers, place names and media into the site's data.js. Usage (from F:/cs2-data): python code/publish.py <site folder>
A lineup is only published once its picture exists; a clip is linked when the file is there."""
import json, os, sys, numpy as np
BLANK=set(__import__('json').load(open('data/capture/ground_skip.json')))          # nothing but bare sand, road or concrete: no help in finding the spot
from lift import lift,settle
OUT=sys.argv[1].rstrip('/\\')+'/'; S=json.load(open('data/site3.json')); OLD=json.load(open('data/old_words.json')); bad=[]; tested=json.load(open('data/capture/results.json')) if os.path.exists('data/capture/results.json') else {}; ALT=json.load(open('data/capture/alts.json')); unsure=0; PICK=json.load(open('data/capture/pos_pick.json')) if os.path.exists('data/capture/pos_pick.json') else {}
REL=json.load(open('data/capture/release.json')); flat=moved=0
CON=json.load(open('data/positions2.json')); TOG=json.load(open('data/together.json'))
TY=dict(smoke='smoke',molotov='molotov',flash='flash',he='HE'); miss=clips=0
cap=lambda s:s[0].upper()+s[1:]
for mk,M in S.items():
    m=mk[3:]; N=json.load(open(f'data/names2/{m}.json',encoding='utf8')); has=lambda p:os.path.exists(OUT+p) or bool(os.environ.get('DRAFT') and p.endswith('.webp'))
    assert len(N['targets'])==len(M['targets']) and len(N['origins'])==len(M['origins']),m
    M['tpos']=M['targets']; M['targets']=[cap(t) for t in N['targets']]; M['origins']=N['origins']
    for k,L in (('target',24),('origin',24)):
        bad+=[(m,k,x) for x in N[k+'s'] if len(x)>L or '\u2014' in x]
    keep=[]
    for l in M['lineups']:
        # places that share a name are one target in the list
        l['target']=M['targets'].index(M['targets'][l['target']])
        if not has(f"img/{m}/{l['id']}.webp"): miss+=1; continue
        v=tested.get(l['id'])
        if v and v.get('alt') is not None: x=ALT[l['id']][v['alt']]; l.update(x['rec']); l['dir']=x['run']['keys'] if x['run'] else None; l['air']=bool(l['dir'] and l['move']=='stand')     # the take used another pro's throw
        # some throws were logged beside a jump that gave them no lift: thrown from the ground, so the page must not say jump
        x=ALT[l['id']][v['alt']] if v and v.get('alt') is not None else dict(rel=REL[l['id']],run=REL[l['id']]['run']); rel=x['rel']; was=(l['jump'],l['move'])
        if v and v.get('how'): l.update(v['how'],**({'move':'stand','dir':None} if v['ok'] and not v['start'] and not v['how']['air'] else {}))                                      # thrown this way in the game
        elif not(v and v['ok']): q=settle(l,x['run'],rel)[0]; l.update({k:q.get(k) for k in('move','jump','dir','air')})
        moved+=(l['jump'],l['move'])!=was
        if l['jump'] and lift(l)<70 and rel['z0']-l['stand'][2]<88: l['jump']=False; l['air']=False; flat+=1
        if v: l['runup']=v['start']
        l['unsure']=not(v and v['ok']); unsure+=l['unsure']
        l['doors']=None if not v or not v['ok'] or 'shut' in v['lands'] else 'open' if {'away','toward'}<=set(v['lands']) else v['doors']          # lands with them shut: nothing to say; lands opened either way: just open
        for k in('air','unsure','doors'):
            if not l.get(k): l.pop(k,None)
        l['clip']=has(f"clips/{m}/{l['id']}.mp4"); clips+=l['clip']
        if has(f"img/{m}/{l['id']}-stand.webp"): l['standpic']=True
        if has(f"img/{m}/{l['id']}-ground.webp") and l['id'] not in BLANK: l['groundpic']=True
        l['name']=f"{M['targets'][l['target']]} {TY[l['type']]} from "+(f"{l['side'].upper()} spawn {l['spawn']}" if l['spawn'] else M['origins'][l['origin']])
        o=[q for q in OLD[mk] if q['type']==l['type'] and q['side']==l['side'] and np.linalg.norm(np.subtract(q['stand'],l['stand']))<20 and abs(q['pitch']-l['pitch'])<1 and abs((q['yaw']-l['yaw']+180)%360-180)<1]
        if o: l['where'],l['aim']=o[0]['where'],o[0]['aim']
        p=np.array(l['path']).reshape(-1,3); p=p[np.unique(np.linspace(0,len(p)-1,min(len(p),14)).round().astype(int))]; l['path']=[int(round(x)) for x in p.ravel()]
        for k in('stand','land','runup'):
            if l[k]: l[k]=[round(x,1) for x in l[k]]
        for k in('map','key','rn','steamid','at','hit','speed'): l.pop(k,None)
        keep.append(l)
    n={}
    for l in keep: n.setdefault((l['side'],l['name']),[]).append(l)
    for q in n.values():
        if len(q)>1:
            for i,l in enumerate(q): l['name']+=f' ({i+1})'
    M['lineups']=keep; ids={l['id'] for l in keep}
    for sd,side in M['sides'].items():
        g=CON[f'{mk}|{sd}']; full={p['c']:p for p in g['pos']}
        for p in side['pos']: o=full[p['c']]; p['kills']=round(o['kd']*((1-o['surv'])*o['n_player']+20)-20*g['kd0'])     # undoes the smoothing in contacts.py: the real count after first contact
        for p in side['pos']: p.update(TOG.get(f"{mk}|{sd}|{p['c']}",{}))
        for p in side['pos']:
            w=N['positions'][f"{sd}-{p['c']}"]; p.update(w); p['clip']=has(f"clips/{m}/pos-{sd}-{p['c']}-view.mp4"); p['lineups']=[q for q in p['lineups'] if q['id'] in ids]; e=p['ex'][PICK.get(f"{m}|pos-{sd}-{p['c']}",0)]; p.update(x=e['x'],y=e['y'],z=e['z'],pitch=e['pitch'],yaw=e['yaw'],enemy=[e['ex'],e['ey'],e['ez'],e['eyaw']]); p.pop('ex',None); p['sees']=[[Z(a),b] for a,b in p['sees'] if b>=.15][:2] if 0 else [x for x in p['sees'] if x[1]>=.15][:2]
            if len(p['name'])>28 or len(p['role'])>95 or '\u2014' in p['role']: bad.append((m,sd,p['c'],p['name'],p['role']))
ZN={'SnipersNest':'window','TopofMid':'top mid','CTSpawn':'CT spawn','TSpawn':'T spawn','BombsiteA':'A site','BombsiteB':'B site','PalaceInterior':'palace','PalaceAlley':'palace alley','TRamp':'A ramp','LongDog':'long dog','BackofA':'back of A','BackofB':'back of B','UnderA':'under A','LongA':'A long','ShortStairs':'short stairs','BPlatform':'B platform','APlatform':'A platform','ARamp':'A ramp','BRamp':'B ramp','TMain':'T main','TSideUpper':'upper T side','TSideLower':'lower T side','Hut':'hut'}
import re
def Z(a): return ZN.get(a) or re.sub(r'(?<=[a-z])(?=[A-Z])',' ',a).lower()
for M in S.values():
    for side in M['sides'].values():
        for p in side['pos']: p['sees']=[[Z(a),b] for a,b in p['sees']]
from bybuy import join
print('spots without a name',join(S,OUT))
r=lambda o:round(o,3) if isinstance(o,float) else {k:r(v) for k,v in o.items()} if isinstance(o,dict) else [r(v) for v in o] if isinstance(o,list) else o
demos=sum(max(s['demos'] for s in M['sides'].values()) for M in S.values())
D=dict(maps=S,totals=dict(games=sum(M['games'] for M in S.values()),demos=demos,lineups=sum(len(M['lineups']) for M in S.values()),tested=clips,ingame=True),**({'media':os.environ['MEDIA']} if os.environ.get('MEDIA') else {}))
js=json.dumps(r(D),ensure_ascii=False,separators=(',',':')); open(OUT+'data.js','w',encoding='utf8',newline='\n').write('window.OPENING_BOOK='+js.replace('<','\\u003c')+';\n')
print('jump label removed',flat,'movement corrected',moved); print('lineups',D['totals']['lineups'],'without picture',miss,'clips',clips,'not confirmed in the game',unsure,'KB',len(js)//1024,'problems',len(bad)); [print(' ',b) for b in bad[:20]]
