"""Which state of the doors and glass does a lineup need? Throw it once in each: shut (glass whole, map just loaded), open the doors' own way, away, toward, and gone. All of it is recorded, so a good take can be used.
Usage (from F:/cs2-data): PROPS=1 python -u code/doorcheck.py <map> ids,comma   ->  data/capture/<map>_retry_doorcheck.mkv and _log.json, and data/capture/doorstate.json {id: {state: units off}}"""
import sys; sys.path.insert(0,'code')
import json,os,time
import cs2,props,capture as C,exactfilm as F
m=sys.argv[1]; ids=sys.argv[2].split(','); T={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']}; best=json.load(open('data/capture/results.json')); ALT=json.load(open('data/capture/alts.json')); W=json.load(open('data/capture/release.json')); X=json.load(open('data/capture/exact.json')); PR=props.wanted(m); OUT='data/capture/doorstate.json'
cams=json.load(open(f'data/capture/{m}_cams.json')); f2=f'data/capture/{m}_cams2.json'; cams2=json.load(open(f2)) if os.path.exists(f2) else {}; cams={**cams,**{i:v[0] for i,v in cams2.items() if i not in cams}}; tag=os.environ.get('TAG') or f'{m}_retry_doorcheck'; c=cs2.attach(); log=[]; q=None; R={i:{} for i in ids}
for state in ('shut','open','away','toward','gone'):
    for side in sorted({T[i]['side'] for i in ids}):
        if state=='shut': C.load(c,m,side); C.MOVED=False
        else: C.team(c,side)
        if q is None: q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
        for i in sorted([i for i in ids if T[i]['side']==side],key=lambda i:(T[i]['type']=='he',i)):          # blasts last: they break glass
            l,b=T[i],best[i]; k=b.get('alt'); n=len(log)
            if k=='x': C.swing(c,dict(l,stand=X[i]['start'],pitch=X[i]['pitch'],yaw=X[i]['yaw']),state); F.film(c,l,dict(X[i],doors=state),cams.get(i),PR.get(i),log)
            else:
                x=dict(rec={},run=W[i]['run'],rel=W[i]) if k is None else ALT[i][k]; seed=next(([e['start'],e['T']] for e in json.load(open(f"data/capture/{b['tag']}_log.json")) if e.get('id')==i and e.get('miss')==b['miss'] and e.get('start') and e.get('T')),None)
                C.PROPS={i:PR[i]} if i in PR else {}; C.swing(c,dict(l,**x['rec']),state); C.throw(c,dict(l,**x['rec'],seed=seed,loose=bool(seed)),cams.get(i),log,x['run'],x['rel'])
                if len(log)>n: log[-1].update(alt=k,doors=state)
            if len(log)>n: R[i][state]=log[-1].get('miss'); print('==',time.strftime('%X'),i,state,R[i][state],flush=True)
cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); D=json.load(open(OUT)) if os.path.exists(OUT) else {}; D.update(R); json.dump(D,open(OUT+'.new','w')); os.replace(OUT+'.new',OUT); print(m,'recorded',len(log),'throws'); [print(i,v) for i,v in R.items()]
