"""Maps for naming the places new lineups are thrown from and land (addlineups.py): names in use in black, the ones that need a name numbered in red.
Usage (from F:/cs2-data): python code/addsheet.py <folder with add_site3.json> [maps]  ->  <folder>/sheets/<map>-<targets|origins>-<floor>.png and <map>-list.txt"""
import sys; sys.path.insert(0,'code')
from common import *
from contacts_places import places
import json,math,collections
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
A=sys.argv[1].rstrip('/')+'/'; D=json.load(open(A+'add_site3.json')); os.makedirs(A+'sheets',exist_ok=True)
for m in sys.argv[2:] or [k[3:] for k in D]:
    mk='de_'+m; M=D[mk]; N=json.load(open(f'data/names2/{m}.json',encoding='utf8')); pf=places(mk); out=[]
    G=pl.scan_parquet(C+'positions.parquet').filter((pl.col('map_name')==mk)&pl.col('alive')).select('X','Y','Z').collect(); G=G.sample(min(50000,G.height),seed=1).to_numpy(); low={'nuke':-480,'vertigo':11700}.get(m,-1e9)
    for kind in('targets','origins'):
        P=M[kind]; had=M['had'][kind=='origins']; zone=pf(np.array(P,float)); known=[(P[i],N[kind][i]) for i in range(had)]; new=[(i,P[i]) for i in range(had,len(P))]
        for fl,f in(('upper',lambda z:z>=low),('lower',lambda z:z<low)):
            g=G[[f(z) for z in G[:,2]]]; k=[(a,n) for a,n in known if f(a[2])]; q=[(i,a) for i,a in new if f(a[2])]
            if not len(g) or not q: continue
            fig,ax=plt.subplots(figsize=(20,20*max(.5,min(1.3,np.ptp(g[:,1])/np.ptp(g[:,0]))))); ax.scatter(g[:,0],g[:,1],s=2,c='#c8cdd6',lw=0); ax.set_aspect('equal')
            for a,n in k: ax.plot(*a[:2],'k.',ms=5); ax.text(a[0]+12,a[1],n,fontsize=8)
            for i,a in q: ax.plot(*a[:2],'o',ms=14,c='#d11',alpha=.75); ax.text(a[0],a[1],str(i),color='w',fontsize=8,ha='center',va='center',weight='bold')
            fig.tight_layout(); fig.savefig(f'{A}sheets/{m}-{kind}-{fl}.png',dpi=72); plt.close(fig)
        for i,a in new:
            L=[l for l in M['lineups'] if l[kind[:-1]]==i]; near=sorted((round(math.dist(a,b)),n) for b,n in known)[:4]
            out.append(f"{kind} {i} at {a} zone '{zone[i]}', {len(L)} lineups ({', '.join(f'{v} {s} {t}' for (s,t),v in collections.Counter((l['side'],l['type']) for l in L).items())}), most used {100*max(l['share'] for l in L):.0f}% of rounds; nearest names: {', '.join(f'{n} ({d})' for d,n in near)}")
    open(f'{A}sheets/{m}-list.txt','w',encoding='utf8').write('\n'.join(out)); print(m,len(out),flush=True)
