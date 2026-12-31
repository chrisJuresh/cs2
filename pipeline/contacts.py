"""Group first contacts into positions: where players stand AND which way they look when the first enemy comes into view.
Usage (from F:/cs2-data): python code/contacts.py  ->  data/positions2.json, data/assign2.parquet"""
import sys; sys.path.insert(0,'code')
from common import *
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
import json, glob
COL=['map_uid','real_round','steamid','side','t','x','y','z','pitch','yaw','enemy','ex','ey','ez','epitch','eyaw','off']
TOP=10
def load(m):
    r=[]; 
    for f in glob.glob(f'data/contact/{m}_contacts*.json'): r+=json.load(open(f))
    return pl.DataFrame(r,schema=COL,orient='row',infer_schema_length=None)
EV=pl.read_parquet(C+'events.parquet').filter((pl.col('type')=='kill')&~pl.col('post_end')).select('map_uid','real_round','a_slot','v_slot',pl.col('time').cast(pl.Float64))
SL=pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','slot','steamid')
from contacts_places import places
def main():
    out={};asg=[]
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
            X=np.c_[P[:,0],P[:,1],P[:,2]*1.6,230*np.cos(y),230*np.sin(y)]; t=cKDTree(X); base=(W['win']==side).mean(); kd0=g['k'].sum()/max(1,g['d'].sum())
            nb=t.query_ball_point(X,190); cnt=np.array([len(b) for b in nb]); free=np.ones(len(X),bool); lab=-np.ones(len(X),int); rows=[]; mn=max(8,.035*nr)
            while len(rows)<16:
                live=np.where(free,cnt,0); i=int(live.argmax())
                if live[i]<mn: break
                b=np.array([a for a in nb[i] if free[a]]); 
                if len(b)<mn: cnt[i]=0; continue
                c=len(rows); free[b]=False; lab[b]=c
                for a in b:
                    for e in nb[a]: cnt[e]-=1
                q=g[b.tolist()]; R=q.unique(['map_uid','real_round']); n=R.height; w=(R['win']==side).mean(); se=np.sqrt(base*(1-base)/n); ff=q['kq'].sum(); fd=(q['dq']>0).sum()
                # picture: a real contact, typical for the group in place, aim and timing, with the enemy close to the crosshair
                Z=X[b]; med=np.median(Z,axis=0); r=q['off'].abs().to_numpy(); dist=np.linalg.norm(q.select('ex','ey').to_numpy()-q.select('x','y').to_numpy(),axis=1)
                epm=q['ep'].mode()[0]; cost=np.linalg.norm(Z-med,axis=1)/60+np.maximum(0,r-8)/8+np.abs(q['pitch'].to_numpy()-q['pitch'].median())/6+(q['ep']!=epm).to_numpy()*1.2+np.abs(dist-np.median(dist))/700
                o=np.argsort(cost)[:6]; ex=[q.row(int(j),named=True) for j in o]; e=ex[0]; vc=q['ep'].value_counts(sort=True)
                rows.append(dict(c=c,x=e['x'],y=e['y'],z=e['z'],pitch=e['pitch'],yaw=e['yaw'],enemy=[e['ex'],e['ey'],e['ez'],e['eyaw']],n=n,n_player=q.height,pick=n/nr,win=w,lift=w-base,lift_adj=(w-base)*.02**2/(.02**2+se**2),ci=1.96*se,kd=(q['k'].sum()+20*kd0)/(q['d'].sum()+20),surv=1-(q['d']>0).mean(),
                    fk=int(ff),fd=int(fd),t=q['t'].median(),t25=q['t'].quantile(.25),t75=q['t'].quantile(.75),dist=float(np.median(dist)),place=q['pp'].mode()[0],sees=[[a,round(c/q.height,3)] for a,c in vc.head(3).iter_rows()],
                    ex=[{k:a[k] for k in('map_uid','real_round','steamid','t','x','y','z','pitch','yaw','enemy','ex','ey','ez','eyaw','off')} for a in ex]))
            mx=max(r['pick'] for r in rows)
            for r in rows: r['score']=round(100*(.5*(r['pick']/mx)**.5+.25*np.clip(.5+r['lift_adj']/.06,0,1)+.25*np.clip(.5+(r['kd']/kd0-1)/.6,0,1)))
            rows=sorted(sorted(rows,key=lambda r:-r['pick'])[:TOP],key=lambda r:-r['score']); out[f'{mk}|{side}']=dict(rounds=nr,demos=len({a['key'] for a in meta}),base=base,kd0=kd0,contacts=g.height,pos=rows)
            asg.append(g.with_columns(c=pl.Series(lab)).filter(pl.col('c').is_in([r['c'] for r in rows])).select('map_uid','real_round','slot','steamid','side',pl.lit(mk).alias('map_name'),'c','t'))
            print('##',mk,side,'rounds',nr,'contacts',g.height,'in groups %.0f%%'%(100*sum(r['n_player'] for r in rows)/g.height),'base %.3f'%base)
            for r in rows: print('  ',r['score'],r['place'],(round(r['x']),round(r['y'])),'yaw',round(r['yaw']),'sees',r['sees'][:2],'at %.0fs'%r['t'],'pick %.0f%% win %.0f±%.0f kd %.2f fight %d-%d'%(100*r['pick'],100*r['win'],100*r['ci'],r['kd'],r['fk'],r['fd']))
    json.dump(out,open('data/positions2.json','w')); pl.concat(asg).write_parquet('data/assign2.parquet')
main()
