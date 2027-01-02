"""Turns the lineups newlineups.py found into full entries beside the ones on the site: new ids, a place to throw from and land, and the steadiest real example.
Nothing that exists is rewritten. Usage (where data/throws_by_map_all is): python code/addlineups.py <site3.json> <used ids.json> <out folder>
-> add_site3.json (same shape as site3.json, only the new lineups, places that are already named first), add_release.json, add_alts.json"""
import sys; sys.path.insert(0,'code')
import json,glob,math,re,collections,os
LEAST,PROS=.01,5
S=json.load(open(sys.argv[1])); used=json.load(open(sys.argv[2])); OUT=sys.argv[3].rstrip('/')+'/'; os.makedirs(OUT,exist_ok=True); D={}; n=collections.Counter()
def place(P,C,r):     # the nearest named place within r, or a new one
    d=[math.dist([P[0],P[1],P[2]*1.3],[c[0],c[1],c[2]*1.3]) for c in C]; i=min(range(len(d)),key=d.__getitem__) if d else 0
    if d and d[i]<=r: return i
    C.append([round(v) for v in P]); return len(C)-1
for f in sorted(glob.glob('data/newlineups/*.json')):
    m=re.search(r'(de_\w+)\.json',f.replace('\\','/'))[1]; M=S[m]; T=[list(c) for c in M['targets']]; O=[list(c) for c in M['origins']]; i=max([int(x.rsplit('-',1)[1][1:]) for x in used if x.startswith(m[3:]+'-')])+1; L=[]
    for l in sorted([l for l in json.load(open(f))['new'] if l['share']>=LEAST and l['players']>=PROS],key=lambda l:(l['side'],-l['share'])):
        l=dict(l); l['id']=f"{m[3:]}-{l['side']}-{l['type'][0]}{i:03d}"; i+=1; l['lift']=l['win']-l.pop('base'); l['target']=place(l['land'],T,170); l['origin']=place(l['runup'] or l['stand'],O,130); L.append(l)
    D[m]=dict(lineups=L,targets=T,origins=O,had=[len(M['targets']),len(M['origins'])]); n['lineups']+=len(L); n['new landing places']+=len(T)-len(M['targets']); n['new throwing places']+=len(O)-len(M['origins'])
ids=[l['id'] for M in D.values() for l in M['lineups']]; assert len(set(ids))==len(ids) and not set(ids)&set(used); print(dict(n))
json.dump(D,open(OUT+'add_first.json','w'))
s=open('code/reps.py',encoding='utf8').read()
for a,b in(('data/site2.frozen.json',OUT+'add_first.json'),('data/throws_by_map/','data/throws_by_map_all/'),('data/site3.json',OUT+'add_site3.json'),('data/capture/release.json',OUT+'add_release.json'),('data/capture/alts.json',OUT+'add_alts.json')):
    assert a in s,a; s=s.replace(f"'{a}'",f"'{b}'") if f"'{a}'" in s else s.replace(a,b)
assert "data/capture/" not in s.split('"""',2)[2] and "'data/site3.json'" not in s; exec(compile(s,'reps','exec'),{'__name__':'reps'})
# two can end up with the same real throw as their example: then they are one lineup, the one thrown more
D=json.load(open(OUT+'add_site3.json')); gone=[]
for M in D.values():
    keep=[]
    for l in sorted(M['lineups'],key=lambda l:-l['share']):
        if any(l['type']==k['type'] and l['side']==k['side'] and math.dist(l['stand'],k['stand'])<1 and math.dist(l['land'],k['land'])<1 for k in keep): gone.append(l['id'])
        else: keep.append(l)
    M['lineups']=sorted(keep,key=lambda l:l['id'].split('-')[1]+l['id'][-3:])
json.dump(D,open(OUT+'add_site3.json','w'))
for f in('add_release.json','add_alts.json'): d=json.load(open(OUT+f)); [d.pop(i) for i in gone]; json.dump(d,open(OUT+f,'w'))
print('same throw twice, left out',gone)
