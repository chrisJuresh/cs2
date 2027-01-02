"""Positions and lineups by what a team could afford: full buys, half buys, ecos and pistol rounds.
Usage (from F:/cs2-data), after contacts.py, kits.py and contact.mjs with DIR=contact_rest: python code/buys.py [maps]  ->  data/buys.json and data/assign_buys.parquet, and data/buys/<map>.txt to read
Spots keep the number contacts.py gave them, so their names and clips still fit. A spot that only matters on another buy gets a number from 100 up,
and keeps it on the next run as long as data/names2/<map>.json holds its "seed" (the centre of the group) beside its name.
Spots from 200 up come from wide.py: they count whichever way the player looks, after the spots that have a direction."""
import sys; sys.path.insert(0,'code')
from common import *
from contacts_places import places
from scipy.spatial import cKDTree
import json, glob, math, os
BUYS=('full','half','eco','pistol'); ECO=2000             # dollars of kit per player: under this nobody but a saver has a main gun
NEAR,SHARE=190,.07                                 # reach of a spot (as in contacts.py), and the share of rounds a spot needs to be in a list
PLAYED=dict(ct=.2,t=.05)                           # or a position that is played in this share of the rounds on that buy (played.py), as on full buys in wide.py
KNOWN,FRESH,FEW=6,12,3                                    # with at least this many rounds: a spot full buys already have, and a new one. A list shorter than FEW says too little to show
WIDE,NEW=250,320                                          # on the smaller samples a known spot reaches further, and a new one has to be clearly somewhere else, or face somewhere else
RAD={'smoke':130,'molotov':140,'flash':230,'he':190}
COL=['map_uid','real_round','steamid','side','t','x','y','z','pitch','yaw','enemy','ex','ey','ez','epitch','eyaw','off']
def classes(r):
    """one row per team and round: the buy it counts for, or null. A full buy counts against another full buy, a half buy or eco against a team that has guns, so easy wins over an eco count for nobody"""
    gun=full(r).select('map_uid','real_round',f=pl.lit(True)); r=r.filter((pl.col('ct_n')==5)&(pl.col('t_n')==5)).join(gun,on=['map_uid','real_round'],how='left'); o=[]
    for s,e,top in(('ct','t',4000),('t','ct',3700)):
        me,foe=pl.col(s+'_eq'),pl.col(e+'_eq')
        o.append(r.with_columns(side=pl.lit(s),buy=pl.when('pistol').then(pl.lit('pistol')).when(pl.col('f')).then(pl.lit('full')).when((foe>=ECO)&(me<ECO)).then(pl.lit('eco')).when((foe>=ECO)&(me<top)).then(pl.lit('half'))))
    return pl.concat(o).drop('f')
def fits(kind,armor,equip,buy):
    """does this player's own kit match the buy? Someone broke in a full buy, or holding a saved rifle on an eco, says little about it"""
    if equip is None: return True                         # kit not recorded
    return kind is not None and armor>0 if buy=='full' else not(buy=='eco' and kind in('rifle','awp'))
def contacts(mk,C2):
    m=mk[3:]; out=[]; meta={}
    for d in('contact','contact_rest'):
        M=json.load(open(f'data/{d}/{mk}.json')); r=[]
        for f in sorted(glob.glob(f'data/{d}/{m}_contacts*.json')): r+=json.load(open(f))
        out.append(pl.DataFrame(r,schema=COL,orient='row',infer_schema_length=None).with_columns(src=pl.lit(d))); meta[d]=M
    d=pl.concat(out).join(C2.select('map_uid','real_round','side','buy','winner_side'),on=['map_uid','real_round','side']).join(SL,on=['map_uid','real_round','steamid'])
    K=pl.DataFrame([(a['map_uid'],a['real_round'],a['key'],a['rn']) for M in meta.values() for a in M],schema=['map_uid','real_round','key','rn'],orient='row').with_columns(pl.col('rn').cast(pl.Int32)).unique(['map_uid','real_round'])
    d=d.join(K,on=['map_uid','real_round'],how='left').join(KIT,on=['key','rn','steamid'],how='left')
    for a,b in(('k','a_slot'),('d','v_slot')):
        q=d.select('map_uid','real_round','slot','t').join(EV.rename({b:'slot'}),on=['map_uid','real_round','slot']).filter(pl.col('time')>=pl.col('t')-.3).group_by('map_uid','real_round','slot').agg(pl.len().alias(a),(pl.col('time')<=pl.col('t')+6).sum().alias(a+'q')); d=d.join(q,on=['map_uid','real_round','slot'],how='left')
    pf=places(mk); return d.with_columns(pl.col('k','kq','d','dq').fill_null(0)).with_columns(ep=pl.Series(pf(d.select('ex','ey','ez').to_numpy())),pp=pl.Series(pf(d.select('x','y','z').to_numpy()))),K
def space(g): y=np.radians(g['yaw'].to_numpy()); P=g.select('x','y','z').to_numpy(); return np.c_[P[:,0],P[:,1],P[:,2]*1.6,230*np.cos(y),230*np.sin(y)]
def greedy(X,mn):
    """the densest groups first, as contacts.py does it: [(centre, members)]"""
    if len(X)<mn: return []
    nb=cKDTree(X).query_ball_point(X,NEAR); cnt=np.array([len(b) for b in nb]); free=np.ones(len(X),bool); out=[]
    while True:
        live=np.where(free,cnt,0); i=int(live.argmax())
        if live[i]<mn: break
        b=np.array([a for a in nb[i] if free[a]])
        if len(b)<mn: cnt[i]=0; continue
        free[b]=False; out.append((X[i],b))
        for a in b:
            for e in nb[a]: cnt[e]-=1
    return out
PLACE,PART=130,.025                               # angles from within PLACE units are one spot; an angle needs this share of rounds to start one
def merged(X,rounds_):
    """the spots of contacts.py: the densest groups, those at the same place taken together, and every other contact from that place with them: [(centres, members)]. Only spots with a contact in SPOT of the rounds count, which the caller checks"""
    S=greedy(X,max(8,PART*rounds_)); main=[]
    for cen,b in S:
        i=next((i for i,(cs,_) in enumerate(main) if np.linalg.norm(cs[0][:3]-cen[:3])<=PLACE),None)
        if i is None: main.append(([cen],list(b)))
        else: main[i][0].append(cen); main[i][1].extend(b)
    if not main: return []
    own=np.zeros(len(X),bool); own[np.concatenate([b for _,b in main]).astype(int)]=True; rest=np.flatnonzero(~own); D=np.linalg.norm(X[rest][:,None,:3]-np.array([cs[0][:3] for cs,_ in main])[None],axis=2); j=D.argmin(1); ok=D[np.arange(len(rest)),j]<=PLACE
    return [(cs,np.sort(np.r_[np.array(b,int),rest[ok&(j==i)]])) for i,(cs,b) in enumerate(main)]
def numbers(q,base,kd0,nr,side):
    n=q.unique(['map_uid','real_round']).height; w=q.unique(['map_uid','real_round']).select((pl.col('winner_side')==side).mean()).item(); dead=int((q['d']>0).sum()); vc=q['ep'].value_counts().sort('count','ep',descending=[True,False])
    kinds=q.filter(pl.col('armor').is_not_null()).select(pl.col('kind').fill_null('pistol')).to_series().value_counts().sort('count','kind',descending=[True,False]); kn=max(1,kinds['count'].sum())
    se=math.sqrt(base*(1-base)/n)
    return dict(n=n,n_player=q.height,pick=n/nr,win=w,lift=w-base,lift_adj=(w-base)*.02**2/(.02**2+se**2),ci=1.96*se,t=q['t'].median(),dist=float(np.median(np.linalg.norm(q.select('ex','ey').to_numpy()-q.select('x','y').to_numpy(),axis=1))),kd=(q['k'].sum()+20*kd0)/(q['d'].sum()+20),kills=int(q['k'].sum()),surv=1-dead/q.height,fk=int(q['kq'].sum()),fd=int((q['dq']>0).sum()),
        t25=q['t'].quantile(.25),t75=q['t'].quantile(.75),sees=[[a,round(c/q.height,3)] for a,c in vc.head(3).iter_rows()],guns=[[a,round(c/kn,3)] for a,c in kinds.iter_rows()])
def example(q):
    """a real moment that is typical in place, aim and timing, as in contacts.py"""
    Z=space(q); med=np.median(Z,axis=0); r=q['off'].abs().to_numpy(); dist=np.linalg.norm(q.select('ex','ey').to_numpy()-q.select('x','y').to_numpy(),axis=1); epm=q['ep'].mode().sort()[0]
    cost=np.linalg.norm(Z-med,axis=1)/60+np.maximum(0,r-8)/8+np.abs(q['pitch'].to_numpy()-q['pitch'].median())/6+(q['ep']!=epm).to_numpy()*1.2+np.abs(dist-np.median(dist))/700
    ex=[q.row(int(j),named=True) for j in np.argsort(cost)[:6]]; e=ex[0]
    return dict(x=e['x'],y=e['y'],z=e['z'],pitch=e['pitch'],yaw=e['yaw'],enemy=[e['ex'],e['ey'],e['ez'],e['eyaw']],place=q['pp'].mode().sort()[0],t=q['t'].median(),dist=float(np.median(dist)),
        ex=[{k:a[k] for k in('map_uid','real_round','steamid','t','x','y','z','pitch','yaw','enemy','ex','ey','ez','eyaw','off')} for a in ex])
def voice(p,kd0,most):   # the same sum as contacts.py: the live tablet weighs spots with it
    c=lambda v:min(1,max(0,v)); return round(100*(.5*math.sqrt(p['pick']/most)+.25*c(.5+p['lift_adj']/.06)+.25*c(.5+(p['kd']/max(kd0,1e-9)-1)/.6)))
def score(p,base,kd,most):   # the order of the file only: the site sorts by use (app.js says why)
    g=(p['win']-base)*.04**2/(.04**2+(p['ci']/1.96)**2); c=lambda v:min(1,max(0,v)); return 50*c(.5+g/.12)+30*c(p['kd']/kd-.5)+20*math.sqrt(p['pick']/most)
def positions(mk,C2,log):
    d,K=contacts(mk,C2); out={}; asg=[]; F=f'data/played/{mk}.json'; played=json.load(open(F)) if os.path.exists(F) else {}
    d=d.filter(pl.Series([fits(k,a or 0,e,b) for k,a,e,b in d.select('kind','armor','equip','buy').iter_rows()])).sort('map_uid','real_round','slot','t')   # the same order every run: ties are broken by it
    rounds_=C2.filter(pl.col('map_name')==mk).join(K.select('map_uid','real_round'),on=['map_uid','real_round'])
    for side in('ct','t'):
        old=POS[f'{mk}|{side}']; broad={p['c']:np.array(p['at'])*[1,1,1.6] for p in old['pos'] if p.get('wide')}; old=dict(old,pos=[p for p in old['pos'] if not p.get('wide')]); g=d.filter((pl.col('side')==side)&pl.col('buy').is_not_null()); X=space(g); buy=g['buy'].to_numpy(); lab=np.full(len(X),-1)
        # the centres contacts.py used: find them again from the same moments, and check they are the same groups
        a=ALL[mk].filter((pl.col('side')==side)); S=merged(space(a),old['rounds']); seeds={p['c']:S[p['g']][0] for p in old['pos']}      # every angle of a spot
        own={}
        keys=a.select(pl.concat_str('map_uid','real_round','steamid',separator='|')).to_series().to_list()
        for p in old['pos']:
            for i in S[p['g']][1]: own[keys[i]]=p['c']
        was=ASG.filter((pl.col('map_name')==mk)&(pl.col('side')==side)&pl.col('c').is_in(list(seeds))).select(pl.concat_str('map_uid','real_round','steamid',separator='|'),'c')
        assert own==dict(was.iter_rows()),(mk,side,'groups differ from assign2.parquet')
        full_=ASG.filter((pl.col('map_name')==mk)&(pl.col('side')==side)&pl.col('c').is_in([*seeds,*broad])); own.update({k:c for k,c in full_.select(pl.concat_str('map_uid','real_round','steamid',separator='|'),'c').iter_rows()})
        gk=g.select(pl.concat_str('map_uid','real_round','steamid',separator='|')).to_series().to_list()
        for i,(k,b) in enumerate(zip(gk,buy)):
            if b=='full': lab[i]=own.get(k,-1)
        # first find the spots that only matter on other buys, over all of those buys, then count every buy with the whole set
        cnt={b:rounds_.filter((pl.col('side')==side)&(pl.col('buy')==b)).height for b in BUYS}; least={b:(max(KNOWN,SHARE*n),max(FRESH,SHARE*n)) for b,n in cnt.items()}; new=[]; off=lambda x:np.array([np.linalg.norm(x-v,axis=-1) for v in [*(v for vs in seeds.values() for v in vs),*new]]+[np.linalg.norm(x[...,:3]-v,axis=-1) for v in broad.values()]).min(0)
        for b in BUYS[1:]:
            if cnt[b]<20: continue
            at=np.nonzero(buy==b)[0]; left=at[off(X[at])>WIDE]
            for cen,_ in greedy(X[left],least[b][1]):
                if off(cen)>=NEW: new.append(cen)
        had={int(k.split('-')[1]):np.array(v['seed']) for k,v in json.load(open(f'data/names2/{mk[3:]}.json',encoding='utf8'))['positions'].items() if k.startswith(side+'-') and 'seed' in v}; byplace={c:v for c,v in had.items() if len(v)==3}; nxt=max([99,*had])+1; had={c:v for c,v in had.items() if len(v)>3}; only={}
        for cen in new:
            c=min(had,key=lambda c:np.linalg.norm(had[c]-cen),default=None)
            if c is None or np.linalg.norm(had[c]-cen)>NEAR: c=nxt; nxt+=1
            had.pop(c,None); seeds[c]=[cen]
        for q in played.get('held',[]) if side=='ct' else []:      # held on these buys only: counted by place, whichever way they look
            cen=np.array(q['at'])*[1,1,1.6]
            put=lambda c:played['ct'].update({b:{**v,str(c):max(q.get(b,0),v.get(str(c),0))} for b,v in played['ct'].items()}); c=min((c for c in seeds if 100<=c<200),key=lambda c:np.linalg.norm(seeds[c][0][:3]-cen),default=None)
            if c is not None and np.linalg.norm(seeds[c][0][:3]-cen)<=WIDE: put(c); continue      # a number on one of these buys already: it is on the others where it is held too
            c=min(byplace,key=lambda c:np.linalg.norm(byplace[c]-cen),default=None)
            if c is None or np.linalg.norm(byplace[c]-cen)>NEAR: c=nxt; nxt+=1
            byplace.pop(c,None); broad[c]=cen; only[c]=cen; put(c)
        ids=[c for c,vs in seeds.items() for _ in vs]; cens=np.array([v for vs in seeds.values() for v in vs]); round_={**{c:vs[0][:3] for c,vs in seeds.items() if c<100},**broad}; res={}; shown={}
        for b in BUYS:
            at=np.nonzero(buy==b)[0]; nr=cnt[b]; r=rounds_.filter((pl.col('side')==side)&(pl.col('buy')==b))
            if nr<20: res[b]=dict(rounds=nr,pos=[]); continue
            if b!='full': D=np.linalg.norm(X[at][:,None]-cens[None],axis=2); j=D.argmin(1); lab[at]=np.where(D[np.arange(len(at)),j]<=WIDE,np.array(ids)[j],-1)
            if b!='full' and round_: D=np.linalg.norm(X[at][:,None,:3]-np.array(list(round_.values()))[None],axis=2)/np.array([WIDE if c in broad else PLACE for c in round_]); j=D.argmin(1); lab[at]=np.where((lab[at]<0)&(D[np.arange(len(at)),j]<=1),np.array(list(round_))[j],lab[at])
            q=g[at.tolist()].with_columns(c=pl.Series(lab[at])); base=(r['winner_side']==side).mean(); kd0=q['k'].sum()/max(1,q['d'].sum()); rows=[]
            for c in sorted(set(lab[at].tolist())-{-1}):
                z=q.filter(pl.col('c')==c); p=dict(c=int(c),**numbers(z,base,kd0,nr,side))
                if b=='full' or p['n']>=least[b][100<=c<200] or p['n']>=KNOWN and played.get(side,{}).get(b,{}).get(str(c),0)>=PLAYED[side]: rows.append(p)
            rows=sorted(rows,key=lambda p:(-p['pick'],p['c'])) if len(rows)>=FEW else []; most=max([p['pick'] for p in rows],default=1); kd=sum(p['kd']*p['n'] for p in rows)/max(1,sum(p['n'] for p in rows))
            for p in rows: p['best']=score(p,base,kd,most); p['score']=voice(p,kd0,most)
            rows.sort(key=lambda p:(-p['best'],p['c'])); res[b]=dict(rounds=nr,base=base,pos=rows)
            for p in rows:
                if 100<=p['c']<200: shown.setdefault(p['c'],[]).append(q.filter(pl.col('c')==p['c']))
            asg.append(q.filter(pl.col('c').is_in([p['c'] for p in rows])).select('map_uid','real_round','slot','steamid','side',pl.lit(mk).alias('map_name'),pl.lit(b).alias('buy'),'src',pl.col('c').cast(pl.Int64),'t'))
            print(f'## {mk} {side} {b}: rounds {nr}, moments {len(at)}, in groups {100*sum(p["n_player"] for p in rows)/max(1,len(at)):.0f}%, won {base:.2f}',file=log)
            for p in rows: print('  ',f"{p['best']:.0f}",p['c'],next((o['place'] for o in POS[f'{mk}|{side}']['pos'] if o['c']==p['c']),'NEW'),f"n {p['n']} use {p['pick']:.0%} won {p['win']:.0%} kd {p['kd']:.2f}",'sees',p['sees'][:2],'guns',p['guns'][:3],file=log)
        out[side]=dict(buys=res,extra=[{**dict(c=int(c),seed=[round(float(v),1) for v in (only[c] if c in only else seeds[c][0])]),**example(pl.concat(shown[c])),**{k:v for k,v in WAS.get((mk,side,c),{}).items() if k in('x','y','z','pitch','yaw','enemy','place','ex')}} for c in sorted(shown)])
    return out,pl.concat(asg)
def lineups(mk,C2,A,out):
    """how often each lineup is thrown on each buy. A throw counts for the nearest lineup by where it left from and where it landed, as in site.py"""
    L=SITE[mk]['lineups']; res={l['id']:{} for l in L}; r=C2.filter((pl.col('map_name')==mk)&pl.col('buy').is_not_null()); nr={(s,b):n for s,b,n in r.group_by('side','buy').len().iter_rows()}
    U=UT.join(r.select('map_uid','real_round','side','buy','winner_side').lazy(),on=['map_uid','real_round']).collect().join(SL.join(pl.read_parquet(C+'round_slots.parquet',columns=['map_uid','real_round','steamid','side']).rename({'side':'s2'}),on=['map_uid','real_round','steamid']).select('map_uid','real_round','steamid','s2'),on=['map_uid','real_round','steamid']).filter(pl.col('side')==pl.col('s2'))
    link={}
    for sd in('ct','t'):
        base={b:r.filter((pl.col('side')==sd)&(pl.col('buy')==b)).select((pl.col('winner_side')==sd).mean()).item() for b in BUYS}
        for ty,R in RAD.items():
            q=[l for l in L if l['side']==sd and l['type']==ty]; v=U.filter((pl.col('side')==sd)&(pl.col('type')==ty))
            if not q or not v.height: continue
            V=np.c_[v.select('x0','y0').to_numpy()/70,v.select('x','y').to_numpy()/R,v['z'].to_numpy()/R*.8].astype(float); T=np.array([[*(np.array(l['stand'][:2])/70),l['land'][0]/R,l['land'][1]/R,l['land'][2]/R*.8] for l in q]); dd,i=cKDTree(T).query(V)
            v=v.with_columns(li=pl.Series(np.where(dd<1.15,i,-1))).filter(pl.col('li')>=0).unique(['map_uid','real_round','li'])
            for (li,b),x in v.group_by(['li','buy']): n=x.height; w=(x['winner_side']==sd).mean(); res[q[li]['id']][b]=[n,round(w,3),round(1.96*math.sqrt(base[b]*(1-base[b])/n),3)]
            z=v.join(A.filter(pl.col('side')==sd).select('map_uid','real_round','steamid','c','buy'),on=['map_uid','real_round','steamid','buy'])
            for (b,c,li),x in z.group_by(['buy','c','li']): link.setdefault((sd,b,c),[]).append((x.height,q[li]['id']))
    for sd in('ct','t'):
        for b,v in out[sd]['buys'].items():
            v['games']=nr.get((sd,b),0)       # rounds behind the lineup counts: more than behind the positions, which need full player tracks
            for p in v['pos']: p['lineups']=[dict(id=i,n=n,share=round(n/p['n_player'],3)) for n,i in sorted(link.get((sd,b,p['c']),[]),key=lambda a:(-a[0],a[1])) if n>=3][:16]
    return res
WAS={(mk,sd,e['c']):e for mk,v in (json.load(open('data/before/buys.json')) if os.path.exists('data/before/buys.json') else {}).items() for sd in('ct','t') for e in v[sd]['extra']}      # a spot that is still there keeps the moment its pictures show
if __name__=='__main__':
    POS=json.load(open('data/positions2.json')); ASG=pl.read_parquet('data/assign2.parquet'); SITE=json.load(open('data/site3.json')); maps=sys.argv[1:] or sorted(SITE)
    EV=pl.read_parquet(C+'events.parquet',columns=['type','post_end','map_uid','real_round','a_slot','v_slot','time']).filter((pl.col('type')=='kill')&~pl.col('post_end')).select('map_uid','real_round','a_slot','v_slot',pl.col('time').cast(pl.Float64))
    SL=pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','slot','steamid'); KIT=pl.concat([pl.read_parquet(f,columns=['key','rn','steamid','kind','armor','equip']) for f in sorted(glob.glob('data/kits/*.parquet'))],how='vertical_relaxed').with_columns(pl.col('rn').cast(pl.Int32)).unique(['key','rn','steamid'],keep='first',maintain_order=True)
    UT=pl.scan_parquet(C+'utility.parquet').drop_nulls(['x','y','z','x0','y0']).select('map_uid','real_round','type','steamid','x0','y0','x','y','z'); C1=classes(rounds()); C2=classes(rounds()); ALL={}; os.makedirs('data/buys',exist_ok=True)
    for mk in maps:
        r=[]; log=open(f'data/buys/{mk}.txt','w',encoding='utf8')
        for f in glob.glob(f'data/contact/{mk[3:]}_contacts*.json'): r+=json.load(open(f))
        W=pl.DataFrame([(a['map_uid'],a['real_round']) for a in json.load(open(f'data/contact/{mk}.json'))],schema=['map_uid','real_round'],orient='row')
        ALL[mk]=pl.DataFrame(r,schema=COL,orient='row',infer_schema_length=None).join(W,on=['map_uid','real_round']).join(SL,on=['map_uid','real_round','steamid'])
        out,a=positions(mk,C2,log); out['lineups']=lineups(mk,C1,a,out); log.close(); json.dump(out,open(f'data/buys/{mk}.json','w')); a.write_parquet(f'data/buys/{mk}.parquet'); print(mk,{s:{b:(v['rounds'],len(v['pos'])) for b,v in out[s]['buys'].items()} for s in('ct','t')},'new spots',[len(out[s]['extra']) for s in('ct','t')],flush=True)
    # every map counted so far, so maps can be done one by one or side by side
    done=[mk for mk in sorted(SITE) if all(os.path.exists(f'data/buys/{mk}.{e}') for e in('json','parquet'))]; t=f'data/buys.{os.urandom(4).hex()}'
    json.dump({mk:json.load(open(f'data/buys/{mk}.json')) for mk in done},open(t+'.json','w')); os.replace(t+'.json','data/buys.json'); pl.concat([pl.read_parquet(f'data/buys/{mk}.parquet') for mk in done]).write_parquet(t+'.parquet'); os.replace(t+'.parquet','data/assign_buys.parquet')
