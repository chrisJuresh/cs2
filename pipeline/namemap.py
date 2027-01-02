"""A picture for naming spots: the walked ground of a map, every name already in use (black), and the spots that still need one (red, numbered as in the printed list).
Usage (from F:/cs2-data): python code/namemap.py <map> [folder]  ->  <folder>/<map>-<floor>.png and the list"""
import sys; sys.path.insert(0,'code')
from common import *
import json,math
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
W_=np.array([1,1,1.6])
def need(m):
    mk='de_'+m; P=json.load(open('data/positions2.json')); B=json.load(open('data/buys.json'))[mk]; N=json.load(open(f'data/names2/{m}.json',encoding='utf8'))['positions']; H=json.load(open(f'data/holds/{mk}.json')); HN=json.load(open(f'data/holdnames/{mk}.json',encoding='utf8')); OLD=json.load(open('data/before/positions2.json')); OB=json.load(open('data/before/buys.json'))[mk]; known=[]; new=[]
    for sd in('ct','t'):
        old={p['c']:p for p in OLD[f'{mk}|{sd}']['pos']}
        for p in P[f'{mk}|{sd}']['pos']:
            k=f"{sd}-{p['c']}"; at=p.get('at') or [p[q] for q in 'xyz']; w=N.get(k); ok=w and (math.dist(w['at'],at)<=150 if 'at' in w else p['c'] in old and math.dist([old[p['c']][q] for q in 'xyz'],[p[q] for q in 'xyz'])<200)
            known.append((at,w['name'])) if ok else new.append((k,at,p['place'],f"{100*p['pick']:.0f}% sees {p['sees'][:3]} yaw {p['yaw']:.0f} at {p['t']:.0f}s"))
        for e in B[sd]['extra']:
            k=f"{sd}-{e['c']}"; at=[e[q] for q in 'xyz']; w=N.get(k); ok=w and 'seed' in w and math.dist(w['seed'],e['seed'])<=190
            if ok: known.append((at,w['name'])); continue
            s=next((p['sees'][:3] for b in B[sd]['buys'].values() for p in b['pos'] if p['c']==e['c']),''); new.append((k+' ('+'/'.join(b for b,v in B[sd]['buys'].items() if any(p['c']==e['c'] for p in v['pos']))+')',at,e['place'],f"sees {s} yaw {e['yaw']:.0f}"))
        known+=[(w['at'],w['name']) for w in HN[sd]]; seen=[]
        for b,L in [('full',H[sd])]+[(b,v[sd]['holds']) for b,v in H.get('buys',{}).items()]:
            for h in L:
                at=[h[q] for q in 'xyz']
                if any(w['when']==h['when'] and math.dist(w['at'],at)<150 for w in HN[sd]) or any(w==h['when'] and math.dist(a,at)<150 for w,a in seen): continue
                seen.append((h['when'],at)); near=next((w['name'] for w in sorted(HN[sd],key=lambda w:math.dist(w['at'],at)) if math.dist(w['at'],at)<150),None); new.append((f"{sd} dot {h['when']} ({b})",at,h['place'],f"{100*max(h.get('early',0),h.get('late',0),h.get('share',0)):.0f}%"+(f", named {near} for another moment" if near else '')))
    return known,new
if __name__=='__main__':
    m=sys.argv[1]; out=sys.argv[2] if len(sys.argv)>2 else 'data/namemap'; os.makedirs(out,exist_ok=True); known,new=need(m)
    G=pl.scan_parquet(C+'positions.parquet').filter((pl.col('map_name')=='de_'+m)&pl.col('alive')).select('X','Y','Z').collect(); G=G.sample(min(60000,G.height),seed=1).to_numpy(); low={'nuke':-480,'vertigo':11700}.get(m,-1e9)
    for fl,f in(('upper',lambda z:z>=low),('lower',lambda z:z<low)):
        g=G[[f(z) for z in G[:,2]]]
        if not len(g): continue
        fig,ax=plt.subplots(figsize=(20,20*max(.5,min(1.3,np.ptp(g[:,1])/np.ptp(g[:,0]))))); ax.scatter(g[:,0],g[:,1],s=2,c='#c8cdd6',lw=0); ax.set_aspect('equal'); ax.grid(alpha=.3); done=set()
        for at,n in known:
            if f(at[2]) and (n,round(at[0]/200),round(at[1]/200)) not in done: done.add((n,round(at[0]/200),round(at[1]/200))); ax.plot(*at[:2],'k.',ms=5); ax.text(at[0]+12,at[1],n,fontsize=8)
        for i,(k,at,pl_,s) in enumerate(new):
            if f(at[2]): ax.plot(*at[:2],'o',ms=13,c='#d11',alpha=.75); ax.text(at[0],at[1],str(i+1),color='w',fontsize=8,ha='center',va='center',weight='bold')
        fig.tight_layout(); fig.savefig(f'{out}/{m}-{fl}.png',dpi=70); plt.close(fig)
    for i,(k,at,p,s) in enumerate(new): print(i+1,k,[round(v) for v in at],p,s)
