"""Which smokes and fires are usually in view at every position and for every lineup, in real rounds.
Usage (from F:/cs2-data): python code/always.py [maps]  ->  data/always/<map>_raw.json;  then render/smokesight.mjs <map> always, and always.py --decide
Position: everyone who had their first contact there, at that moment. Lineup: everyone who threw it, at the moment it leaves the hand (aim) and when it lands (land, from the landing camera)."""
import sys; sys.path.insert(0,'code')
import json,glob,os,re,collections,numpy as np,polars as pl
import buys
SAME,PIC=170,(48,29)
C='data/clean/'
def inside(me,S,w=150):
    """parts of the picture: S is n by 3, the middle of a smoke on the ground"""
    d=S+[0,0,55]-np.array([me[0],me[1],me[2]+64]); r=np.linalg.norm(d,axis=1); half=np.degrees(np.arctan2(w,np.maximum(r,1))); y=(np.degrees(np.arctan2(d[:,1],d[:,0]))-me[4]+180)%360-180; p=-np.degrees(np.arctan2(d[:,2],np.hypot(d[:,0],d[:,1])))-me[3]; return (abs(y)<PIC[0]-10+half*.5)&(abs(p)<PIC[1]-5+half*.5)
def places(P,js,w,tot):
    free=np.ones(len(P),bool); out=[]
    while free.any() and len(out)<30:
        I=np.flatnonzero(free); best=max(I[::max(1,len(I)//200)],key=lambda i:w[np.unique(js[I[np.linalg.norm(P[I]-P[i],axis=1)<SAME]])].sum()); c=np.median(P[I[np.linalg.norm(P[I]-P[best],axis=1)<SAME]],axis=0); g=I[np.linalg.norm(P[I]-c,axis=1)<SAME*1.1]
        if not len(g): g=np.array([best]); c=P[best]
        free[g]=False; on=np.unique(js[g])
        if w[on].sum()/tot<.04: break
        out.append((P[g[np.linalg.norm(P[g]-c,axis=1).argmin()]],on))
    return out
def look(me,who,U,lead,tail=.4,other=None):
    """who: [(round key, moment, weight)], U: round key -> [(kind, from, to, x, y, z)]"""
    w=np.array([x[2] for x in who],float); tot=w.sum(); up=[]
    for j,(k,t,_) in enumerate(who):
        for s in U.get(k,()):
            if s[1]+lead[s[0]]<=t<=s[2]-tail and not (other is not None and s[0]==other[0] and abs(s[1]-t)<1.2 and np.hypot(s[3]-other[1],s[4]-other[2])<200): up.append((j,s))
    out=[]
    for kind in('smoke','molotov'):
        q=[(j,s) for j,s in up if s[0]==kind]
        if not q: continue
        P=np.array([s[3:6] for _,s in q],float); js=np.array([j for j,_ in q]); z=inside(me,P)
        if z.any(): out+=[dict(kind=kind,at=[round(float(v),1) for v in c],on=[int(j) for j in on]) for c,on in places(P[z],js[z],w,tot)]
    return dict(me=[round(float(v),2) for v in me],n=len(who),w=[round(float(v),4) for v in w],smokes=out)
def main(m):
    mk='de_'+m; KEY={}
    for d in('contact_rest','contact'):
        f=f'data/{d}/{mk}.json'
        if os.path.exists(f): KEY.update({(a['key'],a['rn']):(a['map_uid'],a['real_round']) for a in json.load(open(f))})
    U={}
    for u,r,k,a,b,x,y,z in pl.scan_parquet(C+'utility.parquet').filter(pl.col('map_uid').str.ends_with(mk)&pl.col('type').is_in(['smoke','molotov'])).select('map_uid','real_round','type','t_start','t_end','x','y','z').drop_nulls().collect().iter_rows(): U.setdefault((u,r),[]).append((k,a,b,x,y,z))
    lead=dict(smoke=1.2,molotov=.5); out={}
    R=[]; [R.extend(json.load(open(f))) for f in sorted(glob.glob(f'data/contact/{m}_contacts*.json'))]; G={}
    for c in R: G.setdefault((c[0],c[1],str(c[2])),[]).append(c)
    A=pl.concat([pl.read_parquet('data/assign2.parquet').filter(pl.col('map_name')==mk).select('map_uid','real_round','steamid','side','c','t'),pl.read_parquet('data/assign_buys.parquet').filter((pl.col('map_name')==mk)&pl.col('c').is_between(100,199)).select('map_uid','real_round','steamid','side','c','t')]).unique(); paths=json.load(open('data/capture/paths.json')); pick=json.load(open('data/capture/pos_pick.json')) if os.path.exists('data/capture/pos_pick.json') else {}
    for (sd,c),g in A.group_by('side','c'):
        i=f'pos-{sd}-{c}'; v=paths.get(f'{m}|{i}'+(f"@{pick[f'{m}|{i}']}" if pick.get(f'{m}|{i}') else ''))
        if not v: continue
        n=collections.Counter((u,r) for u,r in g.select('map_uid','real_round').iter_rows()); out[i]=dict(aim=look(v['me'][v['contact']],[((u,r),t,1/n[u,r]) for u,r,t in g.select('map_uid','real_round','t').iter_rows()],U,lead))
    T=pl.read_parquet(f'data/throws_by_map/{mk}.parquet'); cams=json.load(open(f'data/capture/{m}_cams.json')); cams2=json.load(open(f'data/capture/{m}_cams2.json')); ty={k[0]:g for k,g in T.group_by('type')}; few=[]
    for l in json.load(open('data/site3.json'))[mk]['lineups']:
        g=ty[l['type']]; s=l['stand']; e=(pl.col('yaw')-l['yaw']+180)%360-180
        g=g.filter((pl.col('side')==l['side'])&(((pl.col('px')-s[0])**2+(pl.col('py')-s[1])**2).sqrt()<48)&((pl.col('pitch')-l['pitch']).abs()<4)&(e.abs()<4)&(((pl.col('x')-l['land'][0])**2+(pl.col('y')-l['land'][1])**2).sqrt()<160)) if l['move']=='stand' else g.filter((pl.col('side')==l['side'])&((((pl.col('px')-s[0])**2+(pl.col('py')-s[1])**2).sqrt()<90)|(((pl.col('sx')-s[0])**2+(pl.col('sy')-s[1])**2).sqrt()<90))&((pl.col('pitch')-l['pitch']).abs()<6)&(e.abs()<6)&(((pl.col('x')-l['land'][0])**2+(pl.col('y')-l['land'][1])**2).sqrt()<160))
        who=[(KEY[k,r],t,f) for k,r,t,f in g.select('key','rn','t','fly').iter_rows() if (k,r) in KEY]
        if len(who)<5: few.append(l['id'])
        if not who: continue
        o=dict(aim=look([*s,l['pitch'],l['yaw']],[(k,t,1) for k,t,_ in who],U,lead)); cam=cams2.get(l['id']) or cams.get(l['id'])
        if cam:
            if isinstance(cam[0],list): cam=cam[0]
            o['land']=look([cam[0],cam[1],cam[2]-64,cam[3],cam[4]],[(k,t+f+.6,1) for k,t,f in who],U,lead,other=(l['type'],*l['land'][:2]))
        out[l['id']]=o
    os.makedirs('data/always',exist_ok=True); json.dump(out,open(f'data/always/{m}_raw.json','w')); top=sorted((round(sum(v['aim']['w'][j] for j in {j for s in v['aim']['smokes'] for j in s['on']})/sum(v['aim']['w']),2) for v in out.values()),reverse=True); print(m,'subjects',len(out),'positions',sum(k.startswith('pos') for k in out),'few rounds',len(few),'before the wall check: over 75%',sum(x>.75 for x in top),'over 50%',sum(x>.5 for x in top),flush=True)
if __name__=='__main__':
    for m in sys.argv[1:] or sorted(os.path.basename(f)[3:-8] for f in glob.glob('data/throws_by_map/*.parquet')): main(m)
