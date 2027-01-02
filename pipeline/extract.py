"""Stream a raw tar; for every grenade recover stance, aim, throw strength, movement and flight path."""
import polars as pl, numpy as np, tarfile, io, sys, os, re, json
from concurrent.futures import ProcessPoolExecutor
T={'CSmokeGrenade':'smoke','CFlashbang':'flash','CMolotovGrenade':'molotov','CIncendiaryGrenade':'molotov','CHEGrenade':'he',
   'CSmokeGrenadeProjectile':'smoke','CFlashbangProjectile':'flash','CMolotovProjectile':'molotov','CHEGrenadeProjectile':'he'}
def one(args):
    key,gb,tb,rb=args
    try:
        g=pl.read_parquet(io.BytesIO(gb)).drop_nulls(['X','Y','Z','thrower_steamid'])
        g=g.with_columns(type=pl.col('grenade_type').replace_strict(T,default=None)).drop_nulls('type').sort('entity_id','tick')
        t=pl.read_parquet(io.BytesIO(tb),columns=['tick','steamid','X','Y','Z','pitch','yaw','side','health'])
        fr=pl.read_parquet(io.BytesIO(rb)).select('round_num','freeze_end').drop_nulls()
        ids=t['steamid'].unique().to_list(); P={s:t.filter(pl.col('steamid')==s).unique('tick').sort('tick') for s in ids}
        P={s:(d['tick'].to_numpy(),d.select('X','Y','Z','pitch','yaw').to_numpy(),d['side'].to_list()) for s,d in P.items()}
        fz=dict(fr.iter_rows()); out=[]
        # entity ids are reused: split when the tick jumps
        g=g.with_columns(seg=((pl.col('tick').diff().fill_null(999)>32)|(pl.col('entity_id')!=pl.col('entity_id').shift().fill_null(-1))).cum_sum())
        for (_,),q in g.group_by(['seg'],maintain_order=True):
            if q.height<8: continue
            s,ty,rn=q['thrower_steamid'][0],q['type'][0],q['round_num'][0]
            if s not in P or rn not in fz: continue
            tk=q['tick'].to_numpy(); xyz=q.select('X','Y','Z').to_numpy().astype(float); T0=int(tk[0])
            pt,pv,ps=P[s]; i=np.searchsorted(pt,T0)
            if i>=len(pt) or pt[i]!=T0 or i<100: continue
            step=np.linalg.norm(np.diff(xyz,axis=0),axis=1); mv=np.nonzero(step>.5)[0]
            if not len(mv): continue
            last=int(mv[-1])+1
            j=min(3,len(tk)-1); v0=(xyz[j]-xyz[0])/((tk[j]-tk[0])/64)
            back=pv[i-96:i+1]; vel=(back[2:]-back[:-2])[:,:3]*32         # centred velocity
            vz=vel[:,2]; ground=np.abs(vz)<12
            pl_v=vel[-1]; jump=bool(abs(vz[-1])>25 or (np.abs(vz[-14:])>25).any())
            # last tick standing on the ground before release
            k=len(vel)-1
            if jump:
                while k>0 and not ground[k]: k-=1
            st=back[k+1]; hs=float(np.hypot(*vel[max(0,k-1),:2])); rs=float(np.hypot(*pl_v[:2]))
            # where the player last stood still (start of a run-up)
            sp=np.hypot(vel[:,0],vel[:,1]); q0=np.nonzero(sp[:k+1]<8)[0]; still=back[q0[-1]+1] if len(q0) else None
            rel=np.linalg.norm(v0-1.25*np.array([pl_v[0],pl_v[1],pl_v[2]]))
            path=xyz[:last+1]; path=path[np.unique(np.r_[np.arange(0,len(path),6),len(path)-1])]
            f=lambda a:[round(float(z),2) for z in a]
            a=pv[i]
            out.append((key,rn,ty,s,ps[i],(T0-fz[rn])/64,(int(tk[last])-T0)/64,*f(a),*f(st[:3]),*( f(still[:3]) if still is not None else [None]*3),
              len(vel)-1-k if jump else 0,jump,round(hs,1),round(rs,1),round(float(pl_v[2]),1),round(float(rel),1),round(float(np.linalg.norm(v0)),1),*f(xyz[0]),*f(xyz[last]),[round(float(c)) for c in path.ravel()]))
        return key,out,None
    except Exception as e: return key,[],repr(e)
COL=['key','rn','type','steamid','side','t','fly','px','py','pz','pitch','yaw','sx','sy','sz','stx','sty','stz','airticks','jump','ground_speed','rel_speed','rel_vz','strength_v','v0','x0','y0','z0','x','y','z','path']
def items(tar):
    cur=None;buf={}
    with tarfile.open(tar,'r|') as tf:
        for m in tf:
            mm=re.search(r'/(\d{6,})/(m\d+_de_\w+)/(grenades|ticks|rounds)\.parquet$',m.name)
            if not mm: continue
            k=f'{mm[1]}/{mm[2]}'
            if k!=cur: cur,buf=k,{}
            buf[mm[3]]=tf.extractfile(m).read()
            if len(buf)==3: yield k,buf['grenades'],buf['ticks'],buf['rounds']; buf={}
if __name__=='__main__':
    tar,lim=sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 0; n=int(os.environ.get('NW','5')); rows=[];err=0;cnt=0
    from collections import deque
    with ProcessPoolExecutor(n) as ex:
        q=deque()
        def drain():
            global err,cnt
            k,o,e=q.popleft().result(); cnt+=1; rows.extend(o)
            if e: err+=1; print('ERR',k,e)
        try:
            for it in items(tar):
                q.append(ex.submit(one,it))
                if len(q)>n+2: drain()
                if lim and cnt>=lim: break
        except (tarfile.ReadError,EOFError) as e: print('partial tar',e)
        while q: drain()
    d=pl.DataFrame(rows,schema=COL,orient='row',infer_schema_length=None)
    d.write_parquet('data/throws_'+os.path.basename(tar)[:-4]+('_test' if lim else '')+'.parquet'); print(os.path.basename(tar),'maps',cnt,'err',err,'throws',d.height)
