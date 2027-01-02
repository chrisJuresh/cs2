"""Two molotovs thrown to stop a smoke that too few pros repeat for the normal rule, as full lineups, then everything in next/spawn and next/block joined to the site's own lists (with a backup).
Usage (from F:/cs2-data): python code/blockadd.py [join]"""
import json,math,glob,os,sys,shutil,time,numpy as np,polars as pl
OUT='next/block/'; os.makedirs(OUT,exist_ok=True); S=json.load(open('data/site3.json')); N=json.load(open('next/add/add_site3.json')); A=json.load(open('next/spawn/add_site3.json'))
WANT=[('de_nuke','ct',(1801.6,-879.9,-352),(718,-1712,-237)),('de_dust2','t',(20.1,-632.7,5),(773,502,451))]
T=pl.concat([pl.scan_parquet(f).filter(pl.col('type')=='molotov') for f in glob.glob('data/throws_*.parquet') if '_test' not in f],how='diagonal_relaxed').with_columns(m=pl.col('key').str.extract(r'(de_\w+)$'),steamid=pl.col('steamid').cast(pl.String)).filter(pl.col('m').is_in([w[0] for w in WANT])).collect(); D={}
for m,sd,st,ld in WANT:
    q=T.filter((pl.col('m')==m)&(pl.col('side')==sd)&(((pl.col('stx')-st[0])**2+(pl.col('sty')-st[1])**2).sqrt()<60)&(((pl.col('x')-ld[0])**2+(pl.col('y')-ld[1])**2).sqrt()<170)); R=q.to_dicts(); print(m,sd,len(R),'throws by',q['steamid'].n_unique(),[(round(r['pitch'],1),round(r['yaw'],1),round(r['t'],1),round(r['x']),round(r['y']),round(r['z'])) for r in R])
    py=np.median([(r['pitch'],r['yaw']) for r in R],0); x=min(R,key=lambda r:abs(r['pitch']-py[0])+abs(r['yaw']-py[1])+math.dist((r['x'],r['y'],r['z']),ld)/15); L=[l for l in S[m]['lineups'] if l['side']==sd]
    t=min((l for l in L if l['type']=='molotov' and l['jump']),key=lambda l:math.dist(l['stand'],st)); to=min(L,key=lambda l:math.dist(l['land'][:2],ld[:2])); fr=min(L,key=lambda l:math.dist(l['stand'],st)); top=max(int(l['id'].rsplit('-',1)[1][1:]) for X in(S,N,A) if m in X for l in X[m]['lineups'])+1+5; ts=[r['t'] for r in R]
    l=dict(t); l.update(id=f'{m[3:]}-{sd}-m{top:03d}',side=sd,stand=[round(x[c],2) for c in('stx','sty','stz')] if 'stz' in x else list(st),pitch=x['pitch'],yaw=x['yaw'],land=[x['x'],x['y'],x['z']],repeat=len(R),players=q['steamid'].n_unique(),spread=float(np.median([math.dist((r['x'],r['y'],r['z']),(x['x'],x['y'],x['z'])) for r in R])),spawn=None,runup=None,crouch=False,jump=True,move='stand',dir='forward',speed=0.,t=float(np.median(ts)),t25=float(np.percentile(ts,25)),t75=float(np.percentile(ts,75)),key=x['key'],rn=x['rn'],steamid=x['steamid'],at=x['t'],uses=len(R),share=t['share']*len(R)/max(1,t['uses']),target=to['target'],origin=fr['origin'],fly=x.get('fly') or t['fly'])
    print('  ',l['id'],{k:v for k,v in l.items() if k not in('path','steamid')}); print('   to',S[m]['targets'][l['target']],'from',S[m]['origins'][l['origin']]); D[m]=dict(lineups=[l],targets=S[m]['targets'],origins=S[m]['origins'])
json.dump(D,open(OUT+'add_first.json','w')); s=open('code/reps.py',encoding='utf8').read()
for a,b in(('data/site2.frozen.json',OUT+'add_first.json'),('data/site3.json',OUT+'add_site3.json'),('data/capture/release.json',OUT+'add_release.json'),('data/capture/alts.json',OUT+'add_alts.json')): assert s.count(f"'{a}'")==1,a; s=s.replace(f"'{a}'",f"'{b}'")
try: exec(compile(s,'reps','exec'),{'__name__':'reps'})
except (IndexError,ValueError) as e: print('(summary lines skipped:',e,')')
for M in json.load(open(OUT+'add_site3.json')).values():
    for l in M['lineups']: print('   copy',l['id'],'stand',[round(v) for v in l['stand']],'run',l.get('runup'),l['move'],l['jump'],l['btn'],'aim %.1f %.1f'%(l['pitch'],l['yaw']),'land',[round(v) for v in l['land']],'repeat',l['repeat'],l['players'])

if sys.argv[1:]==['join']:
    b=f'data/backup-join-{time.strftime("%m%d-%H%M")}'; os.makedirs(b); J=lambda f:json.load(open(f))
    for f in('data/site3.json','data/capture/release.json','data/capture/alts.json','data/blocks.json','data/why.json'): shutil.copy(f,b)
    S,R,L=J('data/site3.json'),J('data/capture/release.json'),J('data/capture/alts.json')
    for o in('next/spawn/','next/block/'):
        for m,M in J(o+'add_site3.json').items():
            at={l['id']:k for k,l in enumerate(S[m]['lineups'])}
            for l in M['lineups']:
                if l['id'] in at: S[m]['lineups'][at[l['id']]]={**S[m]['lineups'][at[l['id']]],**l}
                else: S[m]['lineups'].append(l)
                print('joined',l['id'],'again' if l['id'] in at else 'new')
        R.update(J(o+'add_release.json')); L.update(J(o+'add_alts.json'))
    W,B=J('data/why.json'),J('data/blocks.json')
    for i,w in (('nuke-ct-m343','Sets off the Ts’ outside smokes on the roof, before they come down.'),('dust2-t-m458','Burns in the air above long, so a CT smoke flying to long goes off early.')):
        W[i]=w
        if i not in B: B.append(i)
    for f,d in(('data/site3.json',S),('data/capture/release.json',R),('data/capture/alts.json',L),('data/why.json',W),('data/blocks.json',B)): json.dump(d,open(f+'.new','w',encoding='utf8'),ensure_ascii=True); os.replace(f+'.new',f)
    print('backup in',b,'lineups now',sum(len(M['lineups']) for M in S.values()))
