"""Every spawn's own version of each hold-W throw (holdw_real.json), as full lineups. Writes only to next/spawn: nothing on the site changes.
Usage (from F:/cs2-data): python code/spawnlineups.py  ->  next/spawn/{add_site3,add_release,add_alts}.json and plan.json: what stays, which lineups get their start moved to the spawn, and which are new"""
import json,math,glob,os,re,collections,numpy as np
S=json.load(open('data/site3.json')); N=json.load(open('next/add/add_site3.json')); H=json.load(open('data/holdw_real.json')); OUT='next/spawn/'; os.makedirs(OUT,exist_ok=True); plan=[]; D={}
R=[r for f in glob.glob('data/spawnruns/*.json') for r in json.load(open(f)) if r['off']<=12 and r['dev']<=8 and r['turn']<=4]; top={}
for m in S: top[m]=max(int(l['id'].rsplit('-',1)[1][1:]) for X in(S,N) for l in X[m]['lineups'])
import polars as pl
T=pl.concat([pl.read_parquet(f,columns=['key','rn','steamid','type','t','sx','sy','sz']).filter((pl.col('t')<4.5)&(pl.col('type')=='smoke')).with_columns(pl.col('steamid').cast(pl.String)) for f in glob.glob('data/throws_*.parquet') if '_test' not in f],how='diagonal_relaxed')
def feet(x):          # where the thrower's feet left the ground
    q=T.filter((pl.col('key')==x['key'])&(pl.col('rn')==x['rn'])&(pl.col('steamid')==str(x['steamid']))&((pl.col('t')-x['t']).abs()<.01)); return [round(float(q[c][0]),2) for c in('sx','sy','sz')]
main=collections.defaultdict(list)
for f in sorted(H,key=lambda f:-f['n']):
    m=f['map']; sp=json.load(open(f'data/spawns/{m}.json'))[f['side']]
    for n,w in sorted(f['spawns'].items(),key=lambda k:-k[1]['n']):
        k=(m,f['side'],f['type'],n); near=lambda X:[l for l in X[m]['lineups'] if l['spawn']==int(n) and l['move']!='stand' and l['side']==f['side'] and l['type']==f['type'] and math.dist(l['land'][:2],f['land'][:2])<200 and abs((l['yaw']-w['yaw']+180)%360-180)<2]
        if w['players']<3 or any(math.dist(f['land'],e)<200 for e in main[k]): continue          # fewer than three pros, or a near copy of this spawn's usual one
        main[k].append(f['land']); s=sp[int(n)-1]; a=math.radians(w['yaw']+w['head']); u=(math.cos(a),math.sin(a)); best=None
        for l in S[m]['lineups']:
            if l['side']!=f['side'] or l['type']!=f['type'] or l['move']=='stand' or math.dist(l['land'][:2],f['land'][:2])>200 or abs((l['yaw']-w['yaw']+180)%360-180)>1.2: continue
            v=(l['stand'][0]-s[0],l['stand'][1]-s[1]); off=abs(v[0]*u[1]-v[1]*u[0]); d=abs(math.hypot(*v)-w['run']); taken=any(p['id']==l['id'] for p in plan)
            if off<18 and v[0]*u[0]+v[1]*u[1]>20 and not taken and (l['spawn']==int(n) or l['spawn'] is None and d<80): best=min(best or (9e9,),(0 if l['spawn'] else 1,d,l['id']))
        if w['n']<5 and not near(S) and f['n']<12 and w['n']==w['players']==3 and len([x for x in f['spawns'].values() if x['players']>=3])<2: continue          # three throws in all: not a lineup
        if not best and near(S): best=(0,0,near(S)[0]['id'])
        if not best and near(N): print('already in the next batch:',near(N)[0]['id']); continue
        g=[r for r in R if r['map']==m and r['side']==f['side'] and r['type']==f['type'] and r['spawn']==int(n) and math.dist((r['x'],r['y'],r['z']),f['land'])<200]
        x=min(g,key=lambda r:abs(r['yaw']-w['yaw'])*20+abs(r['pitch']-w['pitch'])*10+abs(r['run']-w['run'])/4+math.dist((r['x'],r['y']),f['land'][:2])/10)
        old=next((l for l in S[m]['lineups'] if best and l['id']==best[2]),None); state='stays' if old and old['spawn'] else 'start moves to the spawn' if old else 'new'
        if old: i=old['id']
        else: top[m]+=1; i=f"{m[3:]}-{f['side']}-{f['type'][0]}{top[m]:03d}"
        plan.append(dict(id=i,state=state,map=m,side=f['side'],type=f['type'],spawn=int(n),n=w['n'],players=w['players'],run=w['run'],t=w['t'],land=f['land']))
        if state=='stays': continue
        t=old or min((l for l in S[m]['lineups'] if l['side']==f['side'] and l['type']==f['type'] and l['move']=='run' and l['jump']),key=lambda l:math.dist(l['land'],f['land'])); ts=sorted(r['t'] for r in g); l=dict(t); l.update(id=i,stand=feet(x),runup=s,pitch=x['pitch'],yaw=x['yaw'],btn='left',jump=bool(x['jump']),crouch=False,move='run',dir='forward',fly=x['fly'],land=[x['x'],x['y'],x['z']],repeat=w['n'],players=w['players'],spread=w['spread'],spawn=int(n),t=float(np.median(ts)),t25=float(np.percentile(ts,25)),t75=float(np.percentile(ts,75)),key=x['key'],rn=x['rn'],steamid=x['steamid'],at=x['t'],holdw=True)
        if not old: l['share']=t['share']*w['n']/max(1,t['uses']); l['uses']=w['n']
        D.setdefault(m,dict(lineups=[],targets=S[m]['targets'],origins=S[m]['origins']))['lineups'].append(l)
json.dump(plan,open(OUT+'plan.json','w'),indent=0); json.dump(D,open(OUT+'add_first.json','w')); starts={l['id']:l['runup'] for M in D.values() for l in M['lineups']}
s=open('code/reps.py',encoding='utf8').read()
for a,b in(('data/site2.frozen.json',OUT+'add_first.json'),('data/site3.json',OUT+'add_site3.json'),('data/capture/release.json',OUT+'add_release.json'),('data/capture/alts.json',OUT+'add_alts.json')): assert s.count(f"'{a}'")==1,a; s=s.replace(f"'{a}'",f"'{b}'")
try: exec(compile(s,'reps','exec'),{'__name__':'reps'})
except (IndexError,ValueError) as e: print('(summary lines skipped:',e,')')
D=json.load(open(OUT+'add_site3.json'))
for M in D.values():
    for l in M['lineups']: l['runup']=starts[l['id']]
json.dump(D,open(OUT+'add_site3.json','w'))
for p in sorted(plan,key=lambda p:(p['map'],p['side'],str(p['land']),p['spawn'])): print(p['map'][3:],p['side'],p['type'],p['land'],'spawn',p['spawn'],f"{p['n']}x{p['players']}p run {p['run']:.0f}",'->',p['id'],p['state'])
for M in D.values():
    for l in M['lineups']: print(l['id'],'spawn',l['spawn'],'stand',[round(v) for v in l['stand']],'aim %.2f %.2f'%(l['pitch'],l['yaw']),'land',[round(v) for v in l['land']],'path',len(l['path']))
