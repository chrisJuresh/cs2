"""Film lineups whose usual fire or smoke spoiled the throw when it was simply put there first. Two ways:
- late: the fire starts only as the smoke comes down (CTs burn the landing spot). Throw normally, then play that same grenade again and light the fire LEAD seconds before it lands.
- spots: the smoke or fire is up the whole time. Repeat the run that is known to land, with it where it really was in other pro rounds (next/fire_cands.json), until it lands right.
Usage (from F:/cs2-data): python -u code/late.py <map> <late|spots> ids,comma   ->  data/capture/<map>_retry_<way>_fire.mkv and _log.json"""
import sys; sys.path.insert(0,'code')
import json,math,os,re,time
import cs2,props,capture as C
LEAD=float(os.environ.get('LEAD',.7)); GONE='; '.join('ent_remove_all '+k for k in('smokegrenade_projectile','inferno','molotov_projectile','hegrenade_projectile','flashbang_projectile'))
def heard(c,since,what,limit):
    """when and where the server says a grenade of this kind went off"""
    end=time.time()+limit
    while time.time()<end:
        for t,l in list(c.buf):
            m=re.search(r'threw (?:'+what+r')\w* \[(-?\d+) (-?\d+) (-?\d+)\]',l) if t>=since else None
            if m: return t,[int(v) for v in m.groups()]
        time.sleep(.02)
    return None,None
def again(c,l,cam,fire,e,wait):
    """the same grenade once more, seen from the landing camera, with the fire starting just before it lands. wait: seconds from letting the molotov go to its fire"""
    cuts=e['cuts']; go=lambda s,p,y:(C.place(c,s,p,y),cuts.append(time.time())); more=[]
    if isinstance(cam[0],list): cam,more=cam[0],cam[1:]
    c(f'-attack; -attack2; {GONE}; r_drawviewmodel 0; god 1'); C.noclip(c,True); c(C.SLOT['molotov']); time.sleep(1.2); x,y,z=fire['at']; go([x,y,z+40],89,0); time.sleep(.4); c('+attack2'); time.sleep(.5)
    t0=c('sv_rethrow_last_grenade'); land=t0+l['fly']; time.sleep(max(0,land-LEAD-wait-time.time())); let=c('-attack2'); time.sleep(.16); go([cam[0],cam[1],cam[2]-64],cam[3],cam[4]); r=dict(cam=cuts[-1],rel2=t0)
    tf,af=heard(c,let,'molotov|incgrenade|inferno',1.5); tl,at=heard(c,t0,'smokegrenade',max(.5,land+3-time.time())); r.update(land=tl or land,at=at,miss=round(math.dist(at,l['land'])) if at else 9999,fire_at=af,fire_lead=round((tl or land)-tf,2) if tf else None,wait=round(tf-let,2) if tf else None)
    time.sleep(max(0,r['land']+1.7-time.time())); r['end']=time.time()
    if more:
        r['views']=[]
        for v in more: go([v[0],v[1],v[2]-64],v[3],v[4]); time.sleep(1.45); r['views'].append([cuts[-1],time.time()])
    C.noclip(c,False); c('r_drawviewmodel 1'); return r
if __name__=='__main__':
    m,way,ids=sys.argv[1],sys.argv[2],sys.argv[3].split(','); T={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']}; best=json.load(open('data/capture/results.json')); ALT=json.load(open('data/capture/alts.json')); W=json.load(open('data/capture/release.json')); use={i:x['use'] for i,x in json.load(open(f'data/always/{m}.json')).items()}; cand=json.load(open('next/fire_cands.json'))
    cams=json.load(open(f'data/capture/{m}_cams.json')); f2=f'data/capture/{m}_cams2.json'; cams2=json.load(open(f2)) if os.path.exists(f2) else {}; cams={**cams,**{i:v[0] for i,v in cams2.items() if i not in cams}}; tag=os.environ.get('TAG') or f'{m}_retry_{way}_fire'; c=cs2.attach(); log=[]; side=None; wait=.4
    for i in sorted(ids,key=lambda i:(T[i]['side'],i)):
        l,b=T[i],best[i]
        if l['side']!=side:
            if side is None: C.load(c,m,l['side']); q=cs2.record(f'data/capture/{tag}.mkv'); time.sleep(1.5)
            else: C.team(c,l['side'])
            side=l['side']
        k=b.get('alt'); x=dict(rec={},run=W[i]['run'],rel=W[i]) if k is None else ALT[i][k]; seed=next(([e['start'],e['T']] for e in json.load(open(f"data/capture/{b['tag']}_log.json")) if e.get('id')==i and e.get('miss')==b['miss'] and e.get('start') and e.get('T')),None)
        lim=max(30,min(60,b['miss']+20)); tries=[use[i]] if way=='late' else [use[i]]+[[s] for s in cand.get(i,[])]
        for n,wish in enumerate(tries if way=='spots' else tries*3):
            C.PROPS={} if way=='late' else {i:wish}; C.swing(c,dict(l,**x['rec']),b['doors']); got=[]; C.throw(c,dict(l,**x['rec'],seed=seed,loose=bool(seed)),cams.get(i),got,x['run'],x['rel'])
            if not got or got[-1].get('stuck'): continue
            e=got[-1]; e.update(alt=k,doors=b['doors']); first=e.get('miss',9999)
            if way=='late':
                if first>lim: print(time.strftime('%X'),i,'first throw missed by',first,flush=True); continue
                e.pop('views',None); r=again(c,l,cams[i],next(w for w in wish if w['kind']=='molotov'),e,wait); e.update(r,props=len(wish)); wait=r['wait'] if r['wait'] and .1<r['wait']<1.2 else wait
                good=r['miss']<=lim and r['fire_lead'] is not None and .25<r['fire_lead']<1.3 and math.dist(r['fire_at'][:2],wish[-1]['at'][:2])<120
                if not good: e['miss']=max(e['miss'],9998) if r['miss']<=lim else e['miss']          # lands right, but without the fire as it should be: not to be used
            else: good=first<=lim
            log.append(e); print(time.strftime('%X'),i,'miss',e['miss'],'first',first,'| fire',e.get('fire_at'),'lead',e.get('fire_lead'),'| with',[w['at'] for w in wish],'GOOD' if good else '',flush=True)
            if good: break
    cs2.stop(q); json.dump(log,open(f'data/capture/{tag}_log.json','w')); print(m,'recorded',len(log),'takes of',len(ids),'lineups')
