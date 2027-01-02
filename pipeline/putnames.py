"""Saves the names written for the spots namemap.py lists. Usage (from F:/cs2-data): python code/putnames.py <map> <file>
The file is JSON: {"1":{"name":"...","role":"..."},"4":{"name":"..."}}, numbered as in the list; numbers need a role, dots do not. All of the list has to be in it, and names that were in use stay."""
import sys,json; sys.path.insert(0,'code')
from namemap import need
m,f=sys.argv[1:3]; new=need(m)[1]; W=json.load(open(f,encoding='utf8')); B=json.load(open('data/buys.json'))['de_'+m]; F=f'data/names2/{m}.json'; N=json.load(open(F,encoding='utf8')); G=f'data/holdnames/de_{m}.json'; H=json.load(open(G,encoding='utf8')); bad=[]
if miss:=[i+1 for i in range(len(new)) if str(i+1) not in W]: bad.append(f'missing: {miss}')
for i,(k,at,_,_2) in enumerate(new):
    w=W.get(str(i+1)); 
    if not w: continue
    n=w['name'].strip(); at=[round(v) for v in at]
    if len(n)>28: bad.append(f'{i+1} name over 28 characters: {n}')
    if any(c in n+w.get('role','') for c in '\u2014\u2013'): bad.append(f'{i+1} has a dash')
    if ' dot ' in k: sd,_d,when=k.split()[:3]; H[sd].append(dict(when=when,at=at,name=n)); continue
    r=w.get('role','').strip(); c=k.split()[0]; sd,num=c.split('-')
    if not r or len(r)>95: bad.append(f'{i+1} role missing or over 95 characters ({len(r)})')
    e=next((e for e in B[sd]['extra'] if str(e['c'])==num),None); N['positions'][c]=dict(name=n,role=r,**({'seed':e['seed']} if e else {'at':at}))
import math
for sd in('ct','t'):
    L=H[sd]
    for i,a_ in enumerate(L):
        for b_ in L[:i]:
            if a_['when']==b_['when'] and a_['name'].lower()==b_['name'].lower() and math.dist(a_['at'],b_['at'])>=150: bad.append(f"two {sd} {a_['when']} dots are called {a_['name']}: {b_['at']} and {a_['at']}")
    now={str(p['c']) for p in json.load(open('data/positions2.json'))[f'de_{m}|{sd}']['pos']+B[sd]['extra']}; seen={}
    for c,w in N['positions'].items():
        if c.split('-')[0]==sd and c.split('-')[1] in now: bad+=[f"{c} and {seen[w['name'].lower()]} are both called {w['name']}"] if w['name'].lower() in seen else []; seen[w['name'].lower()]=c
if bad: print('\n'.join(bad)); sys.exit('nothing saved')
json.dump(N,open(F,'w',encoding='utf8'),ensure_ascii=False,indent=1); json.dump(H,open(G,'w',encoding='utf8'),ensure_ascii=False); print('saved',len(new))
