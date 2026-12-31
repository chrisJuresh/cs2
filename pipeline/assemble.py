"""Join stats + geometry + agent wording, drop near-duplicates, write the site's data.js."""
import json,re,sys
import numpy as np
S=json.load(open('data/site_final.json')); OUT='C:/Users/Chris/Desktop/cs2/data.js'; bad=[]
LIM=dict(name=42,where=90,aim=110,why=110)
for mk,M in S['maps'].items():
    m=mk[3:]; N=json.load(open(f'data/names/{m}.json',encoding='utf8')); by={l['id']:l for l in M['lineups']}; alias={}
    ids=[l['id'] for l in M['lineups']]
    for a in range(len(ids)):
        for b in range(a):
            A,B=by[ids[a]],by[ids[b]]
            if ids[a] in alias or ids[b] in alias or A['type']!=B['type'] or A['side']!=B['side'] or A['jump']!=B['jump'] or A['btn']!=B['btn'] or A['move']!=B['move']: continue
            if np.linalg.norm(np.subtract(A['stand'],B['stand']))<25 and abs(A['pitch']-B['pitch'])<1.2 and abs((A['yaw']-B['yaw']+180)%360-180)<1.2:
                k,d=(ids[b],ids[a]) if B['repeat']>=A['repeat'] else (ids[a],ids[b]); alias[d]=k
    def res(i):
        while i in alias: i=alias[i]
        return i
    used=set()
    for sd in('ct','t'):
        for i,p in enumerate(M['sides'][sd]['pos']):
            p.update(N['positions'][f'{sd}-{i+1}']); seen=set(); L=[]
            for q in p['lineups']:
                q['id']=res(q['id'])
                if q['id'] not in seen: seen.add(q['id']); L.append(q)
            p['lineups']=L; used|=seen
    keep=[]
    for l in M['lineups']:
        if l['id'] not in used: continue
        w=N['lineups'][l['id']]; l.update(w)
        for k,v in LIM.items():
            if len(l[k])>v or '\u2014' in l[k]: bad.append((l['id'],k,l[k]))
        if l['type'] not in l['name'].lower(): bad.append((l['id'],'type',l['name']))
        l['stand']=[round(a,1) for a in l['stand']]; l['land']=[round(a,1) for a in l['land']]
        if l['ex'].get('teams'): l['ex']['teams']=[t.replace('-',' ') for t in l['ex']['teams']]
        l['ex'].pop('match',None); l.pop('raw',None); l.pop('id_',None); keep.append(l)
    M['lineups']=keep; print(m,'kept',len(keep),'merged',len(alias))
    nm=[l['name'] for l in keep]; bad+=[(m,'dup name',x) for x in {x for x in nm if nm.count(x)>1}]
S['totals']=dict(games=sum(M['games'] for M in S['maps'].values()),lineups=sum(len(M['lineups']) for M in S['maps'].values()))
print(S['totals'],'problems',len(bad)); [print(' ',b) for b in bad[:30]]
r=lambda o:round(o,4) if isinstance(o,float) else {k:r(v) for k,v in o.items()} if isinstance(o,dict) else [r(v) for v in o] if isinstance(o,list) else o
js=json.dumps(r(S),ensure_ascii=False,separators=(',',':')); open(OUT,'w',encoding='utf8').write('window.OPENING_BOOK='+js.replace('<','\\u003c')+';\n'); print(len(js)//1024,'KB')
# icons as data URIs: masks can't load svg files over file://
import base64
C='C:/Users/Chris/Desktop/cs2/'; css=open(C+'style.css',encoding='utf8').read()
for f in ('smokegrenade','molotov','flashbang','hegrenade'):
    css=css.replace(f'url(assets/{f}.svg)','url(data:image/svg+xml;base64,'+base64.b64encode(open(f'{C}assets/{f}.svg','rb').read()).decode()+')')
open(C+'style.css','w',encoding='utf8').write(css)
