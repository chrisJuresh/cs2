"""Positions that contacts.py misses because players there look more than one way.
contacts.py groups first contacts by place and direction. A place watched from several angles, like cave on Ancient, falls apart into groups that are each too small.
This takes the contacts that are in no group yet and groups them by place alone. A place becomes a position when
- CTs play it in at least USED of the rounds: they hold it for three seconds between 8 and 40 seconds (the same hold as in holds.py), or meet the first enemy there after being there for a while, or
- it has a first contact in at least SEEN of the rounds. For CTs at least READY of the rounds must be by someone who was there already, or it is a place they only run through. For Ts STAY of the rounds by someone who was there already is enough too,
and there are at least LEAST contacts to say how it goes from there. Every hold and contact counts for the nearest position only. They are numbered from 200.
Passing is not enough: ground between two good spots passes too. So a new place also has to be in data/reviewed.json as a number, where somebody looked at it on the map and named it.
Places that pass and were never looked at are printed as TO REVIEW and stay a dot until then.
Usage (from F:/cs2-data), after contacts.py and tracks.py: python code/wide.py <maps>  ->  data/wide/<map>.json and .parquet; then python code/wide.py --join adds them to data/positions2.json and data/assign2.parquet."""
import sys; sys.path.insert(0,'code')
import glob, os
from holds import *
import buys
from contacts_places import places
USED,SEEN,READY,STAY,LEAST,REACH,CLEAR=.2,SPOT,.045,.05,12,250,240     # reach of a spot; a spot found by contacts alone has to be this far from every position
FIRST=200
Z3=np.array([1,1,1.6])
def found(X,rr,low,taken):     # the densest places first
    out=[]; X=X.copy(); rr=np.asarray(rr)
    while len(X):
        nb=cKDTree(X).query_ball_point(X,200); n=np.array([len(b) for b in nb]); i=int(n.argmax()); c=np.median(X[nb[i]],axis=0); z=np.linalg.norm(X-c,axis=1)<=200
        if n[i]<low: break
        if len(np.unique(rr[z]))>=low and all(np.linalg.norm(c-t)>CLEAR for t in taken+out): out.append(c)
        keep=~z; keep[i]=False; X,rr=X[keep],rr[keep]
    return out
def main(m):
    O=json.load(open('data/positions2.json')); AS=pl.read_parquet('data/assign2.parquet').filter((pl.col('map_name')==m)&(pl.col('c')<FIRST)); meta=json.load(open(f'data/contact/{m}.json')); nr=len(meta); r=[]; out={}; asg=[]
    for f in sorted(glob.glob(f'data/contact/{m[3:]}_contacts*.json')): r+=json.load(open(f))
    WIN=pl.DataFrame([(a['map_uid'],a['real_round'],a['win']) for a in meta],schema=['map_uid','real_round','winner_side'],orient='row'); SL=pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','slot','steamid')
    EV=pl.read_parquet(C+'events.parquet').filter((pl.col('type')=='kill')&~pl.col('post_end')).select('map_uid','real_round','a_slot','v_slot',pl.col('time').cast(pl.Float64))
    d=pl.DataFrame(r,schema=buys.COL,orient='row',infer_schema_length=None).join(WIN,on=['map_uid','real_round']).join(SL,on=['map_uid','real_round','steamid'])
    for a,b in(('k','a_slot'),('d','v_slot')):
        q=d.select('map_uid','real_round','slot','t').join(EV.rename({b:'slot'}),on=['map_uid','real_round','slot']).filter(pl.col('time')>=pl.col('t')-.3).group_by('map_uid','real_round','slot').agg(pl.len().alias(a),(pl.col('time')<=pl.col('t')+6).sum().alias(a+'q')); d=d.join(q,on=['map_uid','real_round','slot'],how='left')
    pf=places(m); d=d.with_columns(pl.col('k','kq','d','dq').fill_null(0)).with_columns(ep=pl.Series(pf(d.select('ex','ey','ez').to_numpy())),pp=pl.Series(pf(d.select('x','y','z').to_numpy())),kind=pl.lit(None,pl.Utf8),armor=pl.lit(None,pl.Int64))
    d=d.join(AS.select('map_uid','real_round','steamid','side','c'),on=['map_uid','real_round','steamid','side'],how='left').sort('map_uid','real_round','slot','t')
    A=rounds(); over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}; B,dec=load(m,meta,over); D=B[:,:,:5]; hs=np.arange(N); ix={(a['map_uid'],a['real_round']):i for i,a in enumerate(meta)}; M=np.memmap(f'data/contact/{m}.bin',np.float32,'r',shape=(nr,601,10,6)); RV=json.load(open('data/reviewed.json')).get(m,[])
    h=holds(D,(D[...,3]>0)&((hs[None]<dec[:,None])&(hs>=16)&(hs<80))[:,:,None])
    for side in('ct','t'):
        o=O[f'{m}|{side}']; old=[p for p in o['pos'] if p['c']<FIRST]; g=d.filter((pl.col('side')==side)&pl.col('c').is_null()); X=g.select('x','y','z').to_numpy()*Z3; rr=g.select(pl.struct('map_uid','real_round').rank('dense')).to_series().to_numpy(); at=[]; why=[]
        known=[np.array([p[q] for q in 'xyz'])*Z3 for p in old]
        e=d.filter(pl.col('side')==side); CX=e.select('x','y','z').to_numpy()*W; cr=np.array([ix[q] for q in e.select('map_uid','real_round').iter_rows()]); there=np.zeros(len(cr),bool)
        for i,(sid,t,x,y) in enumerate(e.select('steamid','t','x','y').iter_rows()):     # already around that place a second and a half before
            k=[str(q) for q in meta[cr[i]]['ids']].index(str(sid)); f=max(0,min(600,round(t*8))-12); there[i]=np.hypot(M[cr[i],f,k,0]-x,M[cr[i],f,k,1]-y)<170
        hr=np.zeros(0,int); HX=np.zeros((0,3)); own=np.array([[p[q] for q in 'xyz'] for p in old])*W
        was=json.load(open(f'data/before/wide/{m}.json'))[side] if os.path.exists(f'data/before/wide/{m}.json') else []; seen_=[v for v in RV if v['side']==side]
        if side=='ct': hr,hf,hp=np.nonzero(h); HX=D[hr,hf,hp,:3]*W
        at+=[np.array(p['at'])*Z3 for p in was]; at+=[np.array(v['at'])*Z3 for v in seen_ if v['number'] and all(np.linalg.norm(np.array(v['at'])*Z3-a)>100 for a in at)]
        def credit(Q,P):
            j=np.full(len(Q),-1)
            if len(Q):
                z=np.linalg.norm(Q[:,None]-P[None],axis=2) if len(Q)*len(P)<4e7 else np.concatenate([np.linalg.norm(q[:,None]-P[None],axis=2) for q in np.array_split(Q,20)]); j=z.argmin(1); j=np.where(z[np.arange(len(Q)),j]<=250,j,-1)
            return j
        def near(): D_=np.linalg.norm(X[:,None]-np.array(at)[None],axis=2); j=D_.argmin(1); return np.where(D_[np.arange(len(X)),j]<=REACH,j,-1)
        while at:     # the least played place goes, and leaves its holds and contacts to the others
            P=np.concatenate([own,np.array(at)/Z3*W]); hj,cj=credit(HX,P),credit(CX,P); l=near(); V=[]
            for i in range(len(at)):
                q=len(old)+i; a=np.unique(hr[hj==q]); c=len(np.unique(cr[cj==q]))/nr; b=np.unique(cr[(cj==q)&there]); u=len(np.union1d(a,b))/nr; r_=len(b)/nr; ok=(u>=USED or c>=SEEN and r_>=READY) if side=='ct' else c>=SEEN or r_>=STAY
                V.append((ok and (l==i).sum()>=LEAST,max(u/USED if side=='ct' else r_/STAY,c/SEEN),u,c,r_,len(a)/nr))
            no=[i for i,v in enumerate(V) if not v[0]]
            if not no: break
            i=min(no,key=lambda i:V[i][1]); v=V[i]
            if v[1]>.85: print('   left out',m,side,pf((at[i]/Z3)[None])[0],(at[i]/Z3).round(),f'played {v[2]:.3f} first contact {v[3]:.3f} already there {v[4]:.3f} contacts {(l==i).sum()}')
            at.pop(i)
        if at: why=[v[5] for v in V]
        new=([np.array(s['at'])*Z3 for s in spots(D,h,nr,USED,99,[[p[q] for q in 'xyz'] for p in old]+[(a/Z3).tolist() for a in at])] if side=='ct' else [])+found(X[l<0] if at else X,rr[l<0] if at else rr,SEEN*nr,known+at)
        for a in new:
            if all(np.linalg.norm(a-np.array(v['at'])*Z3)>200 for v in seen_) and all(np.linalg.norm(a-q)>CLEAR for q in at+known): print('   TO REVIEW',m,side,pf((a/Z3)[None])[0],(a/Z3).round())
        base=o['base']; kd0=o['kd0']; rows=[]
        for i in range(len(at)):
            b=np.flatnonzero(l==i); q=g[b.tolist()]; S=buys.space(q); nb=cKDTree(S).query_ball_point(S,190); top=nb[int(np.argmax([len(x) for x in nb]))]; e=buys.example(q[sorted(top)]); p=buys.numbers(q,base,kd0,nr,side); p.pop('guns'); p.pop('kills')
            y=np.radians(q['yaw'].to_numpy()); rows.append(dict(c=FIRST+i,**{k:v for k,v in e.items() if k not in('t','dist')},**p,wide=True,at=[round(float(v),1) for v in at[i]/Z3],hold=round(why[i],3)))
            asg.append(q.select('map_uid','real_round','slot','steamid','side',pl.lit(m).alias('map_name'),pl.lit(FIRST+i,AS.schema['c']).alias('c'),'t'))
            print(f"{m} {side} {FIRST+i} {rows[-1]['place']} at {rows[-1]['at']} played {V[i][2]:.3f} first contact {V[i][3]:.3f} already there {V[i][4]:.3f} pick {p['pick']:.2f} n {p['n']} won {p['win']:.2f} kd {p['kd']:.2f} sees {p['sees']} one way {np.hypot(np.cos(y).mean(),np.sin(y).mean()):.2f} main way {len(top)}/{len(b)}",flush=True)
        # a spot that is still there keeps its number and the moment its pictures show
        cm={}; left=list(was); free=iter(c for c in range(FIRST,FIRST+100) if c not in {p['c'] for p in was})
        for r in sorted(rows,key=lambda r:min([np.linalg.norm((np.array(r['at'])-p['at'])*Z3) for p in was],default=9e9)):
            q=min(left,key=lambda p:np.linalg.norm((np.array(r['at'])-p['at'])*Z3),default=None); c0=r['c']
            if q is not None and np.linalg.norm((np.array(r['at'])-q['at'])*Z3)<=200: left.remove(q); r.update({k:q[k] for k in('c','x','y','z','pitch','yaw','enemy','place','ex','at') if k in q})
            else: r['c']=next(free); print('   NEW',m,side,r['c'],r['place'],r['at'],f"held {r['hold']:.2f} pick {r['pick']:.3f}")
            cm[c0]=r['c']
        for q in left: print('   GONE',m,side,q['c'],q['place'],q['at'])
        if rows: asg[-len(rows):]=[a.with_columns(c=pl.lit(cm[a['c'][0]],AS.schema['c'])) for a in asg[-len(rows):]]
        most=max(p['pick'] for p in old+rows)
        for p in rows: p['score']=buys.voice(p,kd0,most)
        out[side]=rows
    os.makedirs('data/wide',exist_ok=True); json.dump(out,open(f'data/wide/{m}.json','w')); (pl.concat(asg) if asg else AS.clear()).write_parquet(f'data/wide/{m}.parquet')
def join():
    O=json.load(open('data/positions2.json')); AS=pl.read_parquet('data/assign2.parquet').filter(pl.col('c')<FIRST); add=[AS]
    for k in O: m,s=k.split('|'); O[k]['pos']=sorted([p for p in O[k]['pos'] if p['c']<FIRST]+json.load(open(f'data/wide/{m}.json'))[s],key=lambda p:-p['score'])
    for m in sorted({k.split('|')[0] for k in O}): add.append(pl.read_parquet(f'data/wide/{m}.parquet').select(AS.columns).cast(dict(AS.schema)))
    json.dump(O,open('data/positions2.json','w')); pl.concat(add).write_parquet('data/assign2.parquet'); print('positions',{k:len(v['pos']) for k,v in O.items()})
if __name__=='__main__':
    if '--join' in sys.argv: join()
    else:
        for m in sys.argv[1:]: main(m)
