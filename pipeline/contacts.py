"""Group first contacts into positions: where players stand AND which way they look when the first enemy comes into view.
Usage (from F:/cs2-data): python code/contacts.py  ->  data/positions2.json, data/assign2.parquet"""
import sys; sys.path.insert(0,'code')
from common import *
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
import json, glob
COL=['map_uid','real_round','steamid','side','t','x','y','z','pitch','yaw','enemy','ex','ey','ez','epitch','eyaw','off']
BEFORE='data/before/positions2.json'      # the counts on the site now: a spot that is still there keeps its number, and the real moment its pictures show
def flat(p): y=np.radians(p['yaw']); return np.array([p['x'],p['y'],p['z']*1.6,230*np.cos(y),230*np.sin(y)])
def renumber(rows,seeds,old,broad,label):
    """g: the group's place in the order it was found in, which buys.py needs; c: its public number. The closest old spot within 190 units, the size of a group, is the same spot"""
    for r in rows: r['g']=r['c']
    D=sorted((float(min(np.linalg.norm(flat(p)-v) for v in seeds[r['g']])),i,j) for i,r in enumerate(rows) for j,p in enumerate(old)); new={}; used=set()
    for d,i,j in D:
        if d<=190 and i not in new and j not in used: new[i]=j; used.add(j)
    free=iter(c for c in range(100) if c not in {p['c'] for p in old}); m={}
    # a new one at a place that wide.py counts whichever way the player looks, like cave on Ancient, is left to it
    for i,r in reversed(list(enumerate(rows))):
        if i not in new and any(np.linalg.norm(flat(r)[:3]-v)<=150 for v in broad): print('   for wide.py',label,r['place'],(round(r['x']),round(r['y'])),f"{r['pick']:.3f}"); r['g']=None
    ids=[i for i,r in enumerate(rows) if r['g'] is not None]; new={k:new[i] for k,i in enumerate(ids) if i in new}; rows[:]=[rows[i] for i in ids]
    for i,r in enumerate(rows):
        if i in new: p=old[new[i]]; r.update({k:p[k] for k in('c','x','y','z','pitch','yaw','enemy','place','ex')})
        else: r['c']=next(free); print('   NEW',label,r['c'],r['place'],(round(r['x']),round(r['y'])),f"{r['pick']:.3f}")
        m[r['g']]=r['c']
    for j,p in enumerate(old):
        if j not in used: print('   GONE',label,p['c'],p['place'],(round(p['x']),round(p['y'])),f"was {p['pick']:.3f}")
    return m
def load(m):
    r=[]; 
    for f in glob.glob(f'data/contact/{m}_contacts*.json'): r+=json.load(open(f))
    return pl.DataFrame(r,schema=COL,orient='row',infer_schema_length=None)
EV=pl.read_parquet(C+'events.parquet').filter((pl.col('type')=='kill')&~pl.col('post_end')).select('map_uid','real_round','a_slot','v_slot',pl.col('time').cast(pl.Float64))
SL=pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','slot','steamid')
from contacts_places import places
from buys import merged
def main():
    out={};asg=[]; OLD=json.load(open(BEFORE)) if os.path.exists(BEFORE) else {}
    for mk in sorted(ERA):
        m=mk[3:]
        if not glob.glob(f'data/contact/{m}_contacts*.json'): continue
        meta=json.load(open(f'data/contact/{mk}.json')); nr=len(meta); W=pl.DataFrame([(a['map_uid'],a['real_round'],a['win']) for a in meta],schema=['map_uid','real_round','win'],orient='row')
        d=load(m).join(W,on=['map_uid','real_round']).join(SL,on=['map_uid','real_round','steamid']); pf=places(mk)
        # what happens after the contact: kills and deaths for the rest of the round, and who wins the fight in the next six seconds
        k=d.select('map_uid','real_round','slot','t').join(EV.rename({'a_slot':'slot'}),on=['map_uid','real_round','slot']).filter(pl.col('time')>=pl.col('t')-.3).group_by('map_uid','real_round','slot').agg(k=pl.len(),kq=(pl.col('time')<=pl.col('t')+6).sum())
        v=d.select('map_uid','real_round','slot','t').join(EV.rename({'v_slot':'slot'}),on=['map_uid','real_round','slot']).filter(pl.col('time')>=pl.col('t')-.3).group_by('map_uid','real_round','slot').agg(d=pl.len(),dq=(pl.col('time')<=pl.col('t')+6).sum())
        d=d.join(k,on=['map_uid','real_round','slot'],how='left').join(v,on=['map_uid','real_round','slot'],how='left').with_columns(pl.col('k','kq','d','dq').fill_null(0)).with_columns(ep=pl.Series(pf(d.select('ex','ey','ez').to_numpy())),pp=pl.Series(pf(d.select('x','y','z').to_numpy())))
        for side in('ct','t'):
            g=d.filter(pl.col('side')==side); y=np.radians(g['yaw'].to_numpy()); P=g.select('x','y','z').to_numpy()
            X=np.c_[P[:,0],P[:,1],P[:,2]*1.6,230*np.cos(y),230*np.sin(y)]; base=(W['win']==side).mean(); kd0=g['k'].sum()/max(1,g['d'].sum())
            seeds={}; lab=-np.ones(len(X),int); rows=[]; rd=g.select(pl.struct('map_uid','real_round').rank('dense')).to_series().to_numpy(); was=OLD.get(f'{mk}|{side}',{}).get('pos',[]); old=[p for p in was if p['c']<100]; broad=[np.array(p['at'])*[1,1,1.6] for p in was if p.get('wide')]
            G=merged(X,nr); print('   shares',[round(100*len(np.unique(rd[b]))/nr,1) for _,b in sorted(G,key=lambda v:-len(v[1]))])
            for c,(cens,b) in enumerate(G):
                if len(np.unique(rd[b]))<SPOT*nr: continue
                seeds[c]=cens; lab[b]=c
                q=g[b.tolist()]; R=q.unique(['map_uid','real_round']); n=R.height; w=(R['win']==side).mean(); se=np.sqrt(base*(1-base)/n); ff=q['kq'].sum(); fd=(q['dq']>0).sum()
                # picture: a real contact, typical for the group in place, aim and timing, with the enemy close to the crosshair
                at_=b[np.linalg.norm(X[b]-seeds[c][0],axis=1)<=190]; q0=q; q=g[at_.tolist()]; Z=X[at_]; med=np.median(Z,axis=0); r=q['off'].abs().to_numpy(); dist=np.linalg.norm(q.select('ex','ey').to_numpy()-q.select('x','y').to_numpy(),axis=1)
                epm=q['ep'].mode()[0]; cost=np.linalg.norm(Z-med,axis=1)/60+np.maximum(0,r-8)/8+np.abs(q['pitch'].to_numpy()-q['pitch'].median())/6+(q['ep']!=epm).to_numpy()*1.2+np.abs(dist-np.median(dist))/700
                o=np.argsort(cost)[:6]; ex=[q.row(int(j),named=True) for j in o]; e=ex[0]; q=q0; vc=q['ep'].value_counts(sort=True)
                rows.append(dict(c=c,x=e['x'],y=e['y'],z=e['z'],pitch=e['pitch'],yaw=e['yaw'],enemy=[e['ex'],e['ey'],e['ez'],e['eyaw']],n=n,n_player=q0.height,pick=n/nr,win=w,lift=w-base,lift_adj=(w-base)*.02**2/(.02**2+se**2),ci=1.96*se,kd=(q['k'].sum()+20*kd0)/(q['d'].sum()+20),surv=1-(q['d']>0).mean(),
                    fk=int(ff),fd=int(fd),t=q['t'].median(),t25=q['t'].quantile(.25),t75=q['t'].quantile(.75),dist=float(np.median(dist)),place=q['pp'].mode()[0],sees=[[a,round(c/q.height,3)] for a,c in vc.head(3).iter_rows()],
                    ex=[{k:a[k] for k in('map_uid','real_round','steamid','t','x','y','z','pitch','yaw','enemy','ex','ey','ez','eyaw','off')} for a in ex]))
            mx=max(r['pick'] for r in rows)
            for r in rows: r['score']=round(100*(.5*(r['pick']/mx)**.5+.25*np.clip(.5+r['lift_adj']/.06,0,1)+.25*np.clip(.5+(r['kd']/kd0-1)/.6,0,1)))
            rows=sorted(rows,key=lambda r:-r['score']); new=renumber(rows,seeds,old,broad,f'{mk}|{side}'); lab=np.array([new.get(v,-1) for v in lab.tolist()]); out[f'{mk}|{side}']=dict(rounds=nr,demos=len({a['map_uid'] for a in meta_('contact',mk)}),base=base,kd0=kd0,contacts=g.height,pos=rows)
            asg.append(g.with_columns(c=pl.Series(lab)).filter(pl.col('c').is_in([r['c'] for r in rows])).select('map_uid','real_round','slot','steamid','side',pl.lit(mk).alias('map_name'),'c','t'))
            print('##',mk,side,'rounds',nr,'contacts',g.height,'in groups %.0f%%'%(100*sum(r['n_player'] for r in rows)/g.height),'base %.3f'%base)
            for r in rows: print('  ',r['score'],r['place'],(round(r['x']),round(r['y'])),'yaw',round(r['yaw']),'sees',r['sees'][:2],'at %.0fs'%r['t'],'pick %.0f%% win %.0f±%.0f kd %.2f fight %d-%d'%(100*r['pick'],100*r['win'],100*r['ci'],r['kd'],r['fk'],r['fd']))
    json.dump(out,open('data/positions2.json','w')); pl.concat(asg).write_parquet('data/assign2.parquet')
main()
