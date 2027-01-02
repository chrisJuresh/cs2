"""Positions that contacts.py misses because players there look more than one way.
contacts.py groups first contacts by place and direction. A place watched from several angles, like cave on Ancient, falls apart into groups that are each too small.
This takes the contacts that are in no group yet and groups them by place alone. A place becomes a position when
- a CT holds it for three seconds between 8 and 40 seconds in at least HELD of the rounds (the same hold as in holds.py, counted for the spot it is nearest to), or
- it has a first contact in at least SEEN of the rounds,
and there are at least LEAST contacts to say how it goes from there. They are numbered from 200.
Usage (from F:/cs2-data), after contacts.py and tracks.py: python code/wide.py <maps>  ->  data/wide/<map>.json and .parquet; then python code/wide.py --join adds them to data/positions2.json and data/assign2.parquet."""
import sys; sys.path.insert(0,'code')
import glob, os
from holds import *
import buys
from contacts_places import places
HELD,SEEN,LEAST,REACH,CLEAR=.3,.12,12,250,240     # reach of a spot; a spot found by contacts alone has to be this far from every position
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
    A=rounds(); over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}; B,dec=load(m,meta,over); D=B[:,:,:5]; hs=np.arange(N)
    h=holds(D,(D[...,3]>0)&((hs[None]<dec[:,None])&(hs>=16)&(hs<80))[:,:,None])
    for side in('ct','t'):
        o=O[f'{m}|{side}']; old=[p for p in o['pos'] if p['c']<FIRST]; g=d.filter((pl.col('side')==side)&pl.col('c').is_null()); X=g.select('x','y','z').to_numpy()*Z3; rr=g.select(pl.struct('map_uid','real_round').rank('dense')).to_series().to_numpy(); at=[]; why=[]
        known=[np.array([p[q] for q in 'xyz'])*Z3 for p in old]
        if side=='ct':
            hr,hf,hp=np.nonzero(h); HX=D[hr,hf,hp,:3]*W; near_old=np.stack([np.linalg.norm(HX-np.array([p[q] for q in 'xyz'])*W,axis=1) for p in old]).min(0); cand=[np.array(s['at'])*W for s in spots(D,h,nr,.2,99,[[p[q] for q in 'xyz'] for p in old])]
            while cand:     # the least held goes first, and its holds count for what is left
                z=np.stack([np.linalg.norm(HX-c,axis=1) for c in cand]); j=z.argmin(0); own=[len(np.unique(hr[(j==i)&(z[i]<=R_)&(z[i]<near_old)]))/nr for i in range(len(cand))]; i=int(np.argmin(own))
                if own[i]>=HELD: break
                print('   stays a dot',m,pf((cand[i]/W)[None])[0],(cand[i]/W).round(),f'held {own[i]:.2f}'); cand.pop(i)
            for c,o_ in zip(cand,own if cand else []): at.append(c/W*Z3); why.append(o_)
        for c in found(X,rr,.6*SEEN*nr,known+at): at.append(c); why.append(0)
        def near(): D_=np.linalg.norm(X[:,None]-np.array(at)[None],axis=2); j=D_.argmin(1); return np.where(D_[np.arange(len(X)),j]<=REACH,j,-1)
        while at:     # a place with too little to say goes, and leaves its contacts to the others
            l=near(); n=np.array([(l==i).sum() for i in range(len(at))]); seen=np.array([1 if why[i] else len(np.unique(rr[l==i]))/nr for i in range(len(at))])
            if n.min()>=LEAST and seen.min()>=SEEN: break
            i=int(n.argmin()) if n.min()<LEAST else int(seen.argmin()); print('   left out',m,side,pf((at[i]/Z3)[None])[0],(at[i]/Z3).round(),f'held {why[i]:.2f}, {n[i]} contacts, in {seen[i]:.2f}') if seen[i]>.1 else None; at.pop(i); why.pop(i)
        base=o['base']; kd0=o['kd0']; rows=[]
        for i in range(len(at)):
            b=np.flatnonzero(l==i); q=g[b.tolist()]; S=buys.space(q); nb=cKDTree(S).query_ball_point(S,190); top=nb[int(np.argmax([len(x) for x in nb]))]; e=buys.example(q[sorted(top)]); p=buys.numbers(q,base,kd0,nr,side); p.pop('guns'); p.pop('kills')
            y=np.radians(q['yaw'].to_numpy()); rows.append(dict(c=FIRST+i,**{k:v for k,v in e.items() if k not in('t','dist')},**p,wide=True,at=[round(float(v),1) for v in at[i]/Z3],hold=round(why[i],3)))
            asg.append(q.select('map_uid','real_round','slot','steamid','side',pl.lit(m).alias('map_name'),pl.lit(FIRST+i,AS.schema['c']).alias('c'),'t'))
            print(f"{m} {side} {FIRST+i} {rows[-1]['place']} at {rows[-1]['at']} held {why[i]:.2f} first contact in {p['pick']:.2f} n {p['n']} won {p['win']:.2f} kd {p['kd']:.2f} sees {p['sees']} one way {np.hypot(np.cos(y).mean(),np.sin(y).mean()):.2f} main way {len(top)}/{len(b)}",flush=True)
        # a spot that is still there keeps its number and the moment its pictures show
        was=json.load(open(f'data/before/wide/{m}.json'))[side] if os.path.exists(f'data/before/wide/{m}.json') else []; cm={}; left=list(was); free=iter(c for c in range(FIRST,FIRST+100) if c not in {p['c'] for p in was})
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
