"""Independent recount: plain-Python tallies from the source tables, compared with what the site shows."""
import json,collections,polars as pl
C='data/clean/'; S=json.loads(open('C:/Users/Chris/Desktop/cs2/data.js',encoding='utf8').read()[len('window.OPENING_BOOK='):].rstrip().rstrip(';'))
rng={'de_cache':(58,65),'de_overpass':(46,57),'de_train':(26,45),'de_vertigo':(7,24)}
mp={u:(m,int(e[1:])) for u,m,e in pl.read_parquet(C+'maps.parquet').select('map_uid','map_name','event_id').iter_rows()}
early=set(); K=collections.Counter(); D=collections.Counter()
for u,r,t,a,v,pe in pl.scan_parquet(C+'events.parquet').filter(pl.col('type')=='kill').select('map_uid','real_round','time','a_slot','v_slot','post_end').collect().iter_rows():
    if t<20: early.add((u,r))
    elif not pe: K[u,r,a]+=1; D[u,r,v]+=1
win={}; allr={}
for u,r,ce,te,pi,cn,tn,w in pl.read_parquet(C+'rounds.parquet').select('map_uid','real_round','ct_eq','t_eq','pistol','ct_n','t_n','winner_side').iter_rows():
    m,e=mp[u]; lo,hi=rng.get(m,(46,65))
    if m in S['maps'] and lo<=e<=hi and ce is not None and te is not None and ce>=4000 and te>=3700 and not pi and cn==5 and tn==5 and (u,r) not in early: allr[u,r]=(m,w)
P=pl.scan_parquet(C+'positions.parquet').filter((pl.col('t')==20)&pl.col('alive')).select('map_uid','real_round','side','steamid','X','Y','Z').collect()
n=collections.Counter(); rows=[]
for x in P.iter_rows():
    if (x[0],x[1]) in allr: n[x[0],x[1]]+=1; rows.append(x)
slot={(u,r,s):k for u,r,s,k in pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','steamid','slot').iter_rows()}
A={(u,r,s):c for u,r,s,c in pl.read_parquet('data/assign.parquet').select('map_uid','real_round','steamid','c').iter_rows()}
good={k for k,v in n.items() if v==10}; tot=collections.Counter(); w=collections.Counter()
for k in good: m,x=allr[k]; tot[m]+=1; w[m,x]+=1
rd=collections.defaultdict(set); far=collections.Counter(); cnt=collections.Counter(); ks=collections.Counter(); ds=collections.Counter()
cen={(m,s,p['c']):p for m,M in S['maps'].items() for s in('ct','t') for p in M['sides'][s]['pos']}
for u,r,s,i,X,Y,Z in rows:
    if (u,r) not in good: continue
    k=(allr[u,r][0],s,A.get((u,r,i),-1))
    if k not in cen: continue
    p=cen[k]; rd[k].add((u,r)); cnt[k]+=1; far[k]+=((X-p['x'])**2+(Y-p['y'])**2)**.5>260; q=(u,r,slot.get((u,r,i))); ks[k]+=K[q]; ds[k]+=D[q]
print('position keys',list(next(iter(cen.values())))); mx=collections.Counter()
for k,p in cen.items():
    R=rd[k]; pick=len(R)/tot[k[0]]; wn=sum(allr[x][1]==k[1] for x in R)/len(R)
    mx['pick']=max(mx['pick'],abs(pick-p['pick'])); mx['win']=max(mx['win'],abs(wn-p['win'])); mx['far share']=max(mx['far share'],far[k]/cnt[k])
print('rounds',dict(tot)); print('CT base',{m:round(w[m,'ct']/tot[m],3) for m in tot}); print('largest difference vs site',dict(mx),'positions',len(cen))
# lineup share: throws <=75 s from these players landing within the type radius of the shown landing point
U=pl.read_parquet(C+'utility.parquet').filter(pl.col('t_throw')<=75); T=collections.defaultdict(list)
for u,r,i,ty,x,y,z in U.select('map_uid','real_round','steamid','type','x','y','z').iter_rows():
    if (u,r) in good and x is not None:
        k=(allr[u,r][0],None,A.get((u,r,i),-1)); T[u,r,i].append((ty,x,y,z))
side={(u,r,i):s for u,r,s,i,*_ in rows}; by=collections.defaultdict(list)
for (u,r,i),L in T.items(): 
    k=(allr[u,r][0],side.get((u,r,i)),A.get((u,r,i),-1))
    if k in cen: by[k]+=[((u,r),)+l for l in L]
rad=dict(smoke=130,molotov=140,flash=230,he=190); dif=[]
for k,p in cen.items():
    LL={l['id']:l for l in S['maps'][k[0]]['lineups']}
    for q in p['lineups']:
        l=LL[q['id']]; a,b,c=l['land']; R={t[0] for t in by[k] if t[1]==l['type'] and ((t[2]-a)**2+(t[3]-b)**2+(.8*(t[4]-c))**2)**.5<rad[l['type']]}
        dif.append((len(R)/len(rd[k])-q['share'],q['id'],k,round(len(R)/len(rd[k]),3),q['share']))
import statistics as st; print('lineup share: median diff',round(st.median(d[0] for d in dif),4),'n',len(dif)); dif.sort(key=lambda d:-abs(d[0])); [print(d) for d in dif[:12]]
print('--- abs diff >.05:',sum(abs(d[0])>.05 for d in dif),' >.1:',sum(abs(d[0])>.1 for d in dif),' >.2:',sum(abs(d[0])>.2 for d in dif))
print('--- same position, same type, landing spots close together')
c=0
for k,p in cen.items():
    LL={l['id']:l for l in S['maps'][k[0]]['lineups']}; Q=p['lineups']
    for i in range(len(Q)):
        for j in range(i):
            a,b=LL[Q[i]['id']],LL[Q[j]['id']]
            if a['type']!=b['type']: continue
            d=sum((x-y)**2 for x,y in zip(a['land'],b['land']))**.5; sd=sum((x-y)**2 for x,y in zip(a['stand'],b['stand']))**.5
            if d<rad[a['type']]*.75: c+=1; print(k[0][3:],k[1],p['name'],'|',b['id'],b['name'],round(Q[j]['share'],3),'|',a['id'],a['name'],round(Q[i]['share'],3),'| land',round(d),'stand',round(sd))
print(c)
