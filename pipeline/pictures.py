"""Where each position picture and dot picture was really taken, so a picture never ends up on another place when spots get other numbers.
data/capture/pos_at.json: "<map>|pos-<side>-<number>" -> the spot and view it shows; data/capture/hold_at.json: "<map>|<side>-<when>-<x>_<y>" -> the views shown.
bybuy.py gives a spot the picture taken within NEAR units of it that looks the same way, whatever number it was filmed under (field "pic").
Usage (from F:/cs2-data): python code/pictures.py start <data.js>           write both files from the published data
                          python code/pictures.py filmed <map> <id> [...]   these (pos-ct-3, or ct-early-10_20 for a dot) have just been filmed from the present data: note where
                          python code/pictures.py peek <map>                the clips of the usual peek just cut (data/capture/pos_peek_<map>.json) are the ones to show"""
import json,math,os,sys
P,H='data/capture/pos_at.json','data/capture/hold_at.json'; NEAR=100; TURN=30; DOT=60; KEYS=('x','y','z','pitch','yaw','enemy')
read=lambda f: json.load(open(f)) if os.path.exists(f) else {}
turn=lambda a,b: abs((a-b+180)%360-180)
dist=lambda a,b: math.dist([a[k] for k in 'xyz'],[b[k] for k in 'xyz'])
def match(m,sd,spots,at,smoke,has):
    """Give every spot the picture that fits it, nearest first, each picture once; the others have none yet."""
    pre=f'{m}|pos-{sd}-'; A={k[len(m)+1:]:v for k,v in at.items() if k.startswith(pre)}; pairs=sorted((not(a.get('peek') and stem==f"pos-{sd}-{s['c']}"),dist(s,a),stem!=f"pos-{sd}-{s['c']}",i,stem) for i,s in enumerate(spots) for stem,a in A.items() if dist(s,a)<=NEAR and turn(s['yaw'],a['yaw'])<=TURN or a.get('peek') and stem==f"pos-{sd}-{s['c']}" and dist(s,a)<=250); done={}; used=set()
    for _o,d,_,i,stem in pairs:      # its own clip of the usual peek first
        if i in done or stem in used or (has and not has(f'img/{m}/{stem}-view.webp')): continue
        done[i]=stem; used.add(stem)
    for i,s in enumerate(spots):
        for k in('pic','up'): s.pop(k,None)
        stem=done.get(i); own=f"pos-{sd}-{s['c']}"
        if stem:
            a=A[stem]; s.update({k:a[k] for k in KEYS}); s['pics']=True; s['clip']=bool(a['clip'])
            if stem!=own: s['pic']=stem
            q=smoke.get(f'{m}|{stem}')
            if q and (has or dist(a,q)<1): s.update(q); s['up']=sorted(set(q.get('up',[])))      # newer recordings with the usual smoke count once they are published
        else: s['pics']=s['clip']=False
def dots(m,sd,hs,at,VW,has):
    A={k[len(m)+1:]:v for k,v in at.items() if k.startswith(f'{m}|{sd}-')}; key=lambda h:f"{sd}-{h['when']}-{h['x']}_{h['y']}"; here={key(h) for h in hs}
    for h in hs:
        k=key(h); h.pop('pic',None); new=VW.get(k,{}).get('views',[]); tell=lambda v:dict(yaw=round(v['me'][4],1),pitch=round(v['me'][3],1),share=round(v['share'],2),**({'smoke':len(v['smokes'])} if v['smokes'] else {}))
        q=k if k in A else min((o for o,a in A.items() if o not in here and a['when']==h['when'] and dist(a,h)<=DOT),key=lambda o:dist(A[o],h),default=None)
        if q is None: h['views']=[tell(v) for n,v in enumerate(new) if has and has(f"img/{m}/hold-{k}-view{n+1 if n else ''}.webp")]; continue
        out=[]
        for v in A[q]['views']:      # how often they look that way is counted again; a way they hardly look any more loses its picture
            w=min(new,key=lambda w:turn(w['me'][4],v['yaw']),default=None)
            if w is None or turn(w['me'][4],v['yaw'])>TURN: break
            out.append({**v,'share':round(w['share'],2)})
        h['views']=out
        if out and q!=k: h['pic']=q
if __name__=='__main__':
    def load(f): s=open(f,encoding='utf8').read(); return json.loads(s[s.index('=')+1:].rstrip().rstrip(';'))['maps']
    if sys.argv[1]=='start':
        pos,hold={},{}
        for mk,M in load(sys.argv[2]).items():
            for sd,s in M['sides'].items():
                for p in s['pos']+s.get('extra',[]):
                    if p.get('pics') is not False: pos[f"{mk[3:]}|{p.get('pic') or 'pos-%s-%s'%(sd,p['c'])}"]={k:p[k] for k in KEYS}|{'clip':bool(p.get('clip'))}
                for h in [h for v in [s,*s.get('buys',{}).values()] for h in v.get('holds',[])]:
                    if h.get('views'): hold[f"{mk[3:]}|{h.get('pic') or '%s-%s-%s_%s'%(sd,h['when'],h['x'],h['y'])}"]={k:h[k] for k in('when','x','y','z','views')}
        json.dump(pos,open(P,'w')); json.dump(hold,open(H,'w')); print(len(pos),'positions,',len(hold),'dots')
    elif sys.argv[1]=='peek':
        m=sys.argv[2]; pos=read(P); S_='data/capture/pos_smoke.json'; smoke=read(S_); new=read(f'data/capture/pos_peek_{m}.json')
        for k,v in new.items(): pos[k]={q:v[q] for q in KEYS}|dict(clip=True,peek=True); smoke[k]={q:v[q] for q in KEYS}|dict(up=v['up'])
        json.dump(pos,open(P,'w')); json.dump(smoke,open(S_,'w')); print(m,len(new),'usual peeks noted')
    else:
        m=sys.argv[2]; pos,hold=read(P),read(H); O=json.load(open('data/positions2.json')); B=json.load(open('data/buys.json')); pick=read('data/capture/pos_pick.json'); smoke=read('data/capture/pos_smoke.json')
        for i in sys.argv[3:]:
            if not i.startswith('pos-'): hold.pop(f'{m}|{i}',None); continue      # its views are read from data/holdviews again
            _,sd,c=i.split('-'); k=f'{m}|{i}'; p=next(p for p in O[f'de_{m}|{sd}']['pos']+B[f'de_{m}'][sd]['extra'] if p['c']==int(c)); e={q:p[q] for q in KEYS}
            if k in pick: x=p['ex'][pick[k]]; e={**{q:x[q] for q in KEYS[:5]},'enemy':[x['ex'],x['ey'],x['ez'],x['eyaw']]}
            if k in smoke: e.update({q:v for q,v in smoke[k].items() if q in KEYS})
            pos[k]=e|{'clip':True}
        json.dump(pos,open(P,'w')); json.dump(hold,open(H,'w')); print('noted')
