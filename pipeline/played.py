"""How often every numbered position is played on half buys, ecos and pistol rounds, counted as in wide.py for full buys.
CTs: they hold it for three seconds between 8 and 40 seconds, or meet the first enemy there after being there for a while. Ts: only the second, since they wait everywhere before a push.
Without it those buys only list the places where the first enemy appears, and a spot that is held in half of the rounds, like the boxes by B tunnels on Dust 2, is missing.
It also finds the places CTs hold that often on one of these buys but not on full buys ("held"): buys.py gives those a number from 100 up. Places reviewed.json keeps as a dot stay one.
Usage (from F:/cs2-data), after wide.py --join and before buys.py: python code/played.py <map>  ->  data/played/<map>.json {side: {buy: {position: share of rounds}}}"""
import sys; sys.path.insert(0,'code')
from holds import *
from buys import classes
import glob
def main(m):
    meta=json.load(open(f'data/contact_rest/{m}.json')); A=rounds(); KB={(u,r,s):b for u,r,s,b in classes(A).select('map_uid','real_round','side','buy').iter_rows()}; key=[(a['map_uid'],a['real_round']) for a in meta]; ix={k:i for i,k in enumerate(key)}; nr=len(meta); out={}
    over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}; B,dec=load(m,meta,over); D=B[:,:,:5]; hs=np.arange(N); M=np.memmap(f'data/contact_rest/{m}.bin',np.float32,'r',shape=(nr,601,10,6)); C_=[]
    for f in glob.glob(f'data/contact_rest/{m[3:]}_contacts*.json'): C_+=json.load(open(f))
    for sd in('ct','t'):
        P=json.load(open('data/positions2.json'))[f'{m}|{sd}']['pos']; at=[p.get('at') or [p[q] for q in 'xyz'] for p in P]; S=np.array(at)*W; held=[]; on=np.zeros((nr,len(P)),bool); buy=np.array([KB.get((*k,sd)) or '' for k in key]); cr,X=[],[]
        def mark(r,X):
            for a in range(0,len(X),100000): d=np.linalg.norm(X[a:a+100000,None]-S[None],axis=2); j=d.argmin(1); z=d[np.arange(len(j)),j]<=R_; on[r[a:a+100000][z],j[z]]=True
        if sd=='ct': h=holds(D,(D[...,3]>0)&((hs[None]<dec[:,None])&(hs>=16)&(hs<80))[:,:,None]); H_=np.nonzero(h); dots=[v['at'] for v in json.load(open('data/reviewed.json')).get(m,[]) if v['side']=='ct' and not v['number']]
        for c in C_:
            i=ix.get((c[0],c[1]))
            if i is None or c[3]!=sd: continue
            k=[str(q) for q in meta[i]['ids']].index(str(c[2])); hh=max(0,min(600,round(c[4]*8))-12)
            if np.hypot(M[i,hh,k,0]-c[5],M[i,hh,k,1]-c[6])<170: cr.append(i); X.append(c[5:8])
        cr=np.array(cr); X=np.array(X)*W; bs=[b for b in('half','eco','pistol') if (buy==b).sum()]
        def share():
            on[:]=False; mark(cr,X)
            if sd=='ct': mark(H_[0],D[H_][:,:3]*W)
            return {b:on[buy==b].mean(0) for b in bs}
        was=share(); more=[]; up={b:was[b].copy() for b in bs}
        for b in bs if sd=='ct' else ():
            k=np.flatnonzero(buy==b)
            if len(k)<ROUNDS: continue
            seen=[at[j] for j in np.flatnonzero(was[b]>=.2)]
            while new:=spots(D[k],h[k],len(k),.2,ALL_,seen):      # again until nothing is left. Near a number that is only on other buys: that number is on this one too
                for s in new:
                    seen.append(list(s['at'])); q=s['at']*W; v=len(s['rounds'])/len(k); n=np.linalg.norm(S-q,axis=1); j=n.argmin(); near=[i for i,w in enumerate(held) if np.linalg.norm(np.array(w)*W-q)<=R_]
                    if n[j]<=R_: up[b][j]=max(up[b][j],v)
                    elif near: more[near[0]][b]=v
                    elif not any(np.linalg.norm(s['at']-np.array(w))<=200 for w in dots): held.append(s['at']); more.append({b:v})
        S=np.array(at+[list(q) for q in held])*W; on=np.zeros((nr,len(S)),bool); now=share(); n=len(P)
        out[sd]={b:{str(p['c']):round(float(max(now[b][j],up[b][j])),3) for j,p in enumerate(P)} for b in bs}
        if sd=='ct': out['held']=[dict(at=[round(float(v),1) for v in q],**{b:round(float(max(now[b][n+j],more[j].get(b,0))),3) for b in bs}) for j,q in enumerate(held)]
    os.makedirs('data/played',exist_ok=True); json.dump(out,open(f'data/played/{m}.json','w')); print(m,{sd:{b:sum(v>=(.2 if sd=='ct' else .05) for v in x.values()) for b,x in o.items()} for sd,o in out.items() if sd!='held'},'only here',len(out['held']))
if __name__=='__main__': main(sys.argv[1])
