"""Film the throws that are run straight from your own spawn, starting on the spawn: press the key, hold it, let go at the pro's release point. The run length is corrected from where the grenade really left the hand.
Usage (from F:/cs2-data): PROPS=1 python -u code/spawnfilm.py <map> [ids,comma]   ->  data/capture/<map>_retry_fromspawn.mkv and _log.json"""
import sys; sys.path.insert(0,'code')
import json,math,os,time
import cs2,props,capture as C,exactfilm as F
from capture import interp
KEY={'forward':0,'right':-90,'left':90,'back':180}
def need(D,sp): return interp(D,[0,14,72,105,139],[0,.2,.41,.56,.71]) if sp>200 and D<139 else .71+(D-139)/sp if sp>200 else interp(D,[0,8,40,58,76],[0,.2,.41,.56,.71]) if D<76 else .71+(D-76)/sp
if __name__=='__main__':
    m=sys.argv[1]; T={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']}; P={p['id']:p for p in json.load(open('next/spawn/plan.json')) if p['map']=='de_'+m}; ids=sys.argv[2].split(',') if len(sys.argv)>2 else list(P); ALT=json.load(open('data/capture/alts.json')); W=json.load(open('data/capture/release.json')); best=json.load(open('data/capture/results.json')); S=json.load(open(f'data/spawns/de_{m}.json'))
    PR=props.wanted(m); cams=json.load(open(f'data/capture/{m}_cams.json')); f2=f'data/capture/{m}_cams2.json'; cams2=json.load(open(f2)) if os.path.exists(f2) else {}; cams={**cams,**{i:v[0] for i,v in cams2.items() if i not in cams}}; tag=os.environ.get('TAG') or m+'_retry_fromspawn'; c=cs2.attach(); log=[]; side=None; q=None
    for i in sorted(ids,key=lambda i:(T[i]['side'],i)):
        l=T[i]; s=S[l['side']][P[i]['spawn']-1]
        if l['side']!=side:
            if side is None: C.load(c,m,l['side']); q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
            else: C.team(c,l['side'])
            side=l['side']
        opts=[]
        for k,r,w in [(None,l,W[i])]+[(k,dict(l,**a['rec']),dict(a['rel'],run=a['run'])) for k,a in enumerate(ALT.get(i,[]))]:
            run=w.get('run') or {}
            if run.get('keys') not in KEY: continue
            a=math.radians(r['yaw']+KEY[run['keys']]); u=(math.cos(a),math.sin(a)); v=(w['x0']-s[0],w['y0']-s[1]); D=v[0]*u[0]+v[1]*u[1]; y=math.radians(r['yaw']); h=15*math.cos(math.radians(r['pitch'])); side_=abs((v[0]-h*math.cos(y))*u[1]-(v[1]-h*math.sin(y))*u[0])          # the grenade starts a little in front of the eyes, which is off the line of a sideways run
            if side_<6 and D>10: opts.append((k!=best.get(i,{}).get('alt'),side_>2,k is not None,len(opts),k,r,run,u,D))          # the throw that is known to land first
        st=best.get(i,{}).get('doors') or 'shut'; good=False; at=C.spot(c,[s[0],s[1],s[2]]) or [s[0],s[1],s[2]]; print(time.strftime('%X'),i,'spawn',P[i]['spawn'],len(opts),'throws to try',flush=True)
        for *_,k,r,run,u,D in sorted(opts,key=lambda o:o[:4])[:4]:
            sp=run['speed']; t=need(D-(20 if run['keys']=='forward' else 0),sp); seen=[]
            for n in range(5):
                x=dict(pitch=r['pitch'],yaw=r['yaw'],keys=[run['keys']],btn=r['btn'],walk=r['move']=='walk',jump=r['jump'],duck=r['crouch'],ladder=False,airrun=False,wall=False,fire=False,hold=.05 if r['jump'] else 0,T=round(t,3),start=at,ground=None,doors=st,fly=r['fly'],land=r['land'],miss='-')
                C.swing(c,dict(l,**r),st); N=len(log); F.film(c,l,x,cams.get(i),PR.get(i),log)
                if len(log)==N: continue
                e=log[-1]; e['alt']=k; got=(e['p'][0]+e['v'][0]/64-s[0])*u[0]+(e['p'][1]+e['v'][1]/64-s[1])*u[1]; err=got-D; miss=e.get('miss',9999); print('   alt',k,'run',round(D),'T',round(t,3),'left the hand',round(err,1),'units late, speed',e['v'],'miss',miss,flush=True); seen.append((miss,t))
                if miss<=25 and abs(err)<12: good=True; break
                if abs(err)<3 and n>1: break          # as the pro did it, and it still comes down elsewhere: try another pro's
                t=max(.05,t-err/max(sp,1))
            if good or (seen and min(seen)[0]<=45): break
    cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(m,'recorded',len(log),'throws of',len(ids),'lineups')
