"""Adds the new lineups made by addlineups.py to the files the site is built from. Only adds: nothing that is there changes, and a second run does nothing.
Usage (from F:/cs2-data): python code/joinadd.py next/add            (old copies go to <folder>/was)
Do not run it while a script that writes site3.json, release.json, alts.json, names2, cams or always is running. TO=<folder> writes there instead, for a trial."""
import json,os,shutil,sys,time
A=sys.argv[1].rstrip('/')+'/'; TO=os.environ.get('TO','').rstrip('/'); L=lambda f:json.load(open(f,encoding='utf8')); n=0
def save(f,d,**k):
    t=(TO+'/'+f) if TO else f; os.makedirs(os.path.dirname(t),exist_ok=True)
    if not TO and os.path.exists(f): w=f'{A}was/{f}'; os.makedirs(os.path.dirname(w),exist_ok=True); os.path.exists(w) or shutil.copy2(f,w)
    json.dump(d,open(t+'.new','w',encoding='utf8'),**k); os.replace(t+'.new',t)
D=L(A+'add_site3.json'); S=L('data/site3.json'); REL=L('data/capture/release.json'); ALT=L('data/capture/alts.json'); R=L(A+'add_release.json'); X=L(A+'add_alts.json')
for mk,M in D.items():
    m=mk[3:]; O=S[mk]; have={l['id'] for l in O['lineups']}; new=[l for l in M['lineups'] if l['id'] not in have]
    if not new: print(m,'is already in'); continue
    assert len(new)==len(M['lineups']),(m,'only some of them are in'); N=L(f'data/names2/{m}.json'); W=L(f'{A}names_{m}.json')
    for k,h in zip(('targets','origins'),M['had']):
        assert len(O[k])==len(N[k])==h and O[k]==M[k][:h],(m,k,'the places changed since'); w=[W[k][str(i)].strip() for i in range(h,len(M[k]))]; assert all(0<len(x)<=24 and '\u2014' not in x for x in w),(m,k); O[k]=M[k]; N[k]+=w
    O['lineups']+=new; REL.update({l['id']:R[l['id']] for l in new}); ALT.update({l['id']:X[l['id']] for l in new}); n+=len(new); save(f'data/names2/{m}.json',N,ensure_ascii=False,indent=1)
    f=f'data/capture/{m}_cams.json'; save(f,{**L(A+f'capture/{m}_cams.json'),**L(f)}); f=f'data/always/{m}.json'; save(f,{**L(A+f'always/{m}.json'),**L(f)})
if n:          # the counts by buy with the new lineups in: the spots must be the ones in use now
    B=L(A+'buys.json'); W0=L('data/buys.json'); bare=lambda d:{s:dict(extra=d[s]['extra'],buys={b:[{k:x for k,x in p.items() if k!='lineups'} for p in v['pos']] for b,v in d[s]['buys'].items()}) for s in('ct','t')}
    assert all(bare(B[k])==bare(W0[k]) for k in B),'the spots changed: run buys.py again'; ids={l['id'] for M in S.values() for l in M['lineups']}
    assert ids<={i for M in B.values() for i in M['lineups']},'lineups changed: run buys.py again'
    for M in B.values(): M['lineups']={i:v for i,v in M['lineups'].items() if i in ids}
    save('data/buys.json',B)
if n and not TO:
    for m in D: shutil.copy2(f'{A}rawmaps/rawthrows_add_{m[3:]}.json',f'data/capture/rawthrows_add_{m[3:]}.json')
if n: save('data/capture/release.json',REL); save('data/capture/alts.json',ALT); save('data/site3.json',S)
print('added',n,'lineups, now',sum(len(M['lineups']) for M in S.values()))
