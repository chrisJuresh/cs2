"""Join numbers, place names and media into the site's data.js. Usage (from F:/cs2-data): python code/publish.py <site folder>
A lineup is only published once its picture exists; a clip is linked when the file is there."""
import json, os, sys, numpy as np
BLANK=set(__import__('json').load(open('data/capture/ground_skip.json')))          # nothing but bare sand, road or concrete: no help in finding the spot
from lift import lift,settle
OUT=sys.argv[1].rstrip('/\\')+'/'; S=json.load(open('data/site3.json')); OLD=json.load(open('data/old_words.json')); bad=[]; tested=json.load(open('data/capture/results.json')) if os.path.exists('data/capture/results.json') else {}; ALT=json.load(open('data/capture/alts.json')); unsure=0; PICK=json.load(open('data/capture/pos_pick.json')) if os.path.exists('data/capture/pos_pick.json') else {}
EXACT=json.load(open('data/capture/exact.json')) if os.path.exists('data/capture/exact.json') else {}; RAW={}
import glob
HOLDW={p['id'] for p in json.load(open('next/spawn/plan.json'))}
WHY=json.load(open('data/why.json')); BLOCKS=set(json.load(open('data/blocks.json')))
for f in['data/capture/rawthrows.json','data/capture/raw_spawn.json',*(f'data/capture/rawthrows{k}.json' for k in(2,3,4,5)),*sorted(glob.glob('data/capture/rawthrows_add_*.json'))]:
    for i,L in(json.load(open(f)) if os.path.exists(f) else {}).items():
        if i in EXACT: RAW.setdefault(i,[]).extend(L)
def exact(l,v):
    """the throw as exact.py solved it and exactfilm.py filmed it"""
    x=EXACT[l['id']]; g=next(d['g'] for d in RAW[l['id']] if d['k']==x['who']); k=sorted({*range(0,len(g),6),len(g)-1}); own=(302-800*x['hold']) if x['jump'] else 0
    l.update(pitch=x['pitch'],yaw=x['yaw'],stand=(x.get('ground') or l['stand']) if x['keys'] and not x['airrun'] and not x.get('wall') else x['start'],btn=x['btn'],crouch=bool(x['duck']),jump=bool(x['jump']),move='stand' if not x['keys'] or x['airrun'] or x.get('wall') else 'walk' if x['walk'] else 'run',dir='-'.join(x['keys']) or None,air=bool(x['airrun'] or x.get('wall')),land=x['land'],fly=min(x['fly'],l['fly']) if l['type']=='smoke' else x['fly'],path=[c for i in k for c in g[i][1:]])
    if x['ladder']: l['ladder']=True
    if x['jump'] and x['hold']>.28: l['late']='top' if x['hold']<.44 else 'down'
DOORS=json.load(open('data/capture/doorstate.json')) if os.path.exists('data/capture/doorstate.json') else {}; NEAR=json.load(open('data/capture/doornear.json')); KEEP=set(json.load(open('data/capture/doorkeep.json'))); from doorintro import needs          # doorcheck.py threw these once with the doors and glass in every state
REL=json.load(open('data/capture/release.json')); flat=moved=0
NOW=open(OUT+'data.js',encoding='utf8').read(); NOW=json.loads(NOW[NOW.index('=')+1:].rstrip().rstrip(';'))['maps']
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
        v=tested.get(l['id']); ex=bool(v and v.get('alt')=='x')
        if ex: exact(l,v)
        if v and v.get('alt') is not None and not ex: x=ALT[l['id']][v['alt']]; l.update(x['rec']); l['dir']=x['run']['keys'] if x['run'] else None; l['air']=bool(l['dir'] and l['move']=='stand')     # the take used another pro's throw
        # some throws were logged beside a jump that gave them no lift: thrown from the ground, so the page must not say jump
        x=ALT[l['id']][v['alt']] if v and v.get('alt') is not None and not ex else dict(rel=REL[l['id']],run=REL[l['id']]['run']); rel=x['rel']; was=(l['jump'],l['move'])
        if ex: pass
        elif v and v.get('how'): l.update(v['how'],**({'move':'stand','dir':None} if v['ok'] and not v['start'] and not v['how']['air'] else {}))                                      # thrown this way in the game
        elif not(v and v['ok']): q=settle(l,x['run'],rel)[0]; l.update({k:q.get(k) for k in('move','jump','dir','air')})
        moved+=(l['jump'],l['move'])!=was
        if ex and EXACT[l['id']].get('fire'): l['fire']=True
        if not ex and l['jump'] and lift(l)<70 and rel['z0']-l['stand'][2]<88: l['jump']=False; l['air']=False; flat+=1
        if v: l['runup']=v['start']
        l['unsure']=not(v and v['ok']); unsure+=l['unsure']
        l['doors']=None if not v or not v['ok'] or 'shut' in v['lands'] else 'open' if {'away','toward'}<=set(v['lands']) else v['doors']          # lands with them shut: nothing to say; lands opened either way: just open
        if DOORS.get(l['id']) and v and v['ok']:
            l['doors']=needs(DOORS[l['id']],l['type'])
        if l['id'] not in DOORS and l['id'] not in NEAR and l['id'] not in KEEP: l['doors']=None          # nothing to open or break on its way: it only happened to land on a try with the doors open
        for k in('air','unsure','doors'):
            if not l.get(k): l.pop(k,None)
        l['clip']=has(f"clips/{m}/{l['id']}.mp4"); clips+=l['clip']
        if has(f"img/{m}/{l['id']}-stand.webp"): l['standpic']=True
        if has(f"img/{m}/{l['id']}-ground.webp") and l['id'] not in BLANK: l['groundpic']=True
        l['name']=f"{M['targets'][l['target']]} {TY[l['type']]} from "+(f"{l['side'].upper()} spawn {l['spawn']}" if l['spawn'] else M['origins'][l['origin']])
        o=[q for q in OLD[mk] if q['type']==l['type'] and q['side']==l['side'] and np.linalg.norm(np.subtract(q['stand'],l['stand']))<20 and abs(q['pitch']-l['pitch'])<1 and abs((q['yaw']-l['yaw']+180)%360-180)<1]
        if o: l['where'],l['aim']=o[0]['where'],o[0]['aim']
        if l['id'] in HOLDW: l['holdw']=True          # run dead straight from your own spawn: next/spawn/plan.json
        if l['id'] in BLOCKS: l['blocks']=True          # molotovs thrown to set off an enemy smoke early: data/blocks.json
        if l['id'] in WHY: l['why']=WHY[l['id']]          # throws whose point is not where they land: data/why.json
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
    for sd,side in M['sides'].items(): side['pos']=NOW[mk]['sides'][sd]['pos']          # the numbered spots as they are on the site: join() below brings them up to date with the last count
ZN={'SnipersNest':'window','TopofMid':'top mid','CTSpawn':'CT spawn','TSpawn':'T spawn','BombsiteA':'A site','BombsiteB':'B site','PalaceInterior':'palace','PalaceAlley':'palace alley','TRamp':'A ramp','LongDog':'long dog','BackofA':'back of A','BackofB':'back of B','UnderA':'under A','LongA':'A long','ShortStairs':'short stairs','BPlatform':'B platform','APlatform':'A platform','ARamp':'A ramp','BRamp':'B ramp','TMain':'T main','TSideUpper':'upper T side','TSideLower':'lower T side','Hut':'hut'}
import re
def Z(a): return ZN.get(a) or re.sub(r'(?<=[a-z])(?=[A-Z])',' ',a).lower()
from bybuy import join, totals
print('spots without a name',join(S,OUT))
from awps import mark
mark(S)          # after join(), which puts the player colours in
r=lambda o:round(o,3) if isinstance(o,float) else {k:r(v) for k,v in o.items()} if isinstance(o,dict) else [r(v) for v in o] if isinstance(o,list) else o
demos=sum(max(s['demos'] for s in M['sides'].values()) for M in S.values())
for k,M in S.items(): M['spawns']={s:[[round(v) for v in p]+[round(a or 0)] for p,a in zip(P,json.load(open('data/spawnface.json'))[k][s])] for s,P in json.load(open(f'data/spawns/{k}.json')).items()}          # for the spawn picker
D=dict(maps=S,totals=dict(**totals(S),lineups=sum(len(M['lineups']) for M in S.values()),tested=clips,ingame=True),**({'media':os.environ['MEDIA']} if os.environ.get('MEDIA') else {}))
js=json.dumps(r(D),ensure_ascii=False,separators=(',',':')); open(OUT+'data.js','w',encoding='utf8',newline='\n').write('window.OPENING_BOOK='+js.replace('<','\\u003c')+';\n')
print('jump label removed',flat,'movement corrected',moved); print('lineups',D['totals']['lineups'],'without picture',miss,'clips',clips,'not confirmed in the game',unsure,'KB',len(js)//1024,'problems',len(bad)); [print(' ',b) for b in bad[:20]]
