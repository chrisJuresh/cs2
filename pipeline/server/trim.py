"""Reads every downloaded demo and keeps only what the site's scripts use, in the same layout as the S-tier archives: trim/<match>/<map folder>/*.parquet.
The demo itself stays. Runs beside fetch.py and ends when that has finished and everything is read. A demo that fails is listed in trim_bad.txt and tried once.
Usage (in the container, no network): python trim.py"""
import json,os,re,sys,time,hashlib,traceback,polars as pl
from concurrent.futures import ProcessPoolExecutor
DROP={'name','thrower','attacker_name','victim_name','assister_name','player_name','thrower_name'}     # no player names needed
PROPS=['health','armor','has_helmet','has_defuser','inventory','current_equip_value','last_place_name','X','Y','Z','pitch','yaw']
def path(o): return 'dem/'+o['src'].split('/')[0]+'/'+o['path'].replace('/','__')
def quiet():      # the server's own rule: nothing heavy between 02:50 and 04:30
    t=time.localtime(); m=t.tm_hour*60+t.tm_min; return 165<=m<275
def fast(o): return 'fast/'+path(o)[4:].replace('/','@')
def here(o): return fast(o) if os.path.exists(fast(o)) else path(o) if os.path.exists(path(o)) else None
def where(o):
    f=o['path'].split('/')[-1]; q=re.search(r'-m(\d+)-',f); p=re.search(r'-p(\d+)\.dem$',f); mid=o['mid'] or '90'+str(int(hashlib.sha1((o['src']+re.split(r'-m\d-',f)[0]).encode()).hexdigest(),16)%10**7).zfill(7)
    return mid,f"m{q[1] if q else 1}{'_p'+p[1] if p else ''}_"
def patch():      # some demos miss events awpy insists on, number the winners instead of naming them, or hold events out of order
    import awpy.demo as D, awpy.parsers.rounds as R
    if getattr(R,'patched',0): return
    old=R.create_round_df; RS={1:'bomb_exploded',7:'bomb_defused',8:'t_killed',9:'ct_killed',12:'time_ran_out',17:'t_surrender',18:'ct_surrender'}
    def new(ev):
        ev=dict(ev); e=ev['round_end']
        if e['winner'].dtype!=pl.String: e=e.filter(pl.col('winner').cast(pl.Int64).is_in([2,3])).with_columns(winner=pl.col('winner').cast(pl.Int64).replace_strict({2:'T',3:'CT'},return_dtype=pl.String))
        if e['reason'].dtype!=pl.String: e=e.with_columns(reason=pl.col('reason').cast(pl.Int64).replace_strict(RS,default='unknown',return_dtype=pl.String))
        ev['round_end']=e=e.sort('tick'); st=sorted(ev['round_start']['tick'].to_list()); of=ev.get('round_officially_ended'); have=of['tick'].to_list() if of is not None and of.height else []
        add=[]
        for t in e['tick'].to_list():
            nx=min([x for x in st if x>t],default=t+10**6)
            if not any(t<h<=nx for h in have): add.append(min(t+320,nx-1 if nx>t+1 else t))
        ev['round_officially_ended']=pl.DataFrame({'event':['official_end']*(len(have)+len(add)),'tick':sorted(have+add)},schema={'event':pl.String,'tick':e['tick'].dtype})
        r=old(ev).sort('start'); return r.with_columns(round_num=pl.int_range(1,r.height+1,dtype=r['round_num'].dtype))
    R.create_round_df=new; R.patched=1; num=R.apply_round_num
    R.apply_round_num=lambda df,rounds_df,tick_col='tick': num(df=df.sort(tick_col,maintain_order=True),rounds_df=rounds_df,tick_col=tick_col)
    for m in list(sys.modules.values()):
        if getattr(m,'create_round_df',None) is old: m.create_round_df=new
def once():      # awpy reads every tick twice, once for the match state and once for the players; this asks for both together. It also skips the sounds and shots nobody uses here
    import awpy.demo as D
    if getattr(D,'joined',0): return
    old=D.Demo.parse_ticks; D.joined=1
    def both(self,player_props=None,other_props=None):
        if other_props and not player_props:
            base=['last_place_name','X','Y','Z','health','team_name']; a=old(self,player_props=sorted(set(base+PROPS)),other_props=other_props); self._state=[c for c in other_props if c in a.columns]; self._both=a; return a
        a=self.__dict__.pop('_both',None); return old(self,player_props=player_props,other_props=other_props) if a is None or set(player_props)-set(a.columns) else a.drop(self._state)
    D.Demo.parse_ticks=both
SKIP={'player_sound','weapon_fire','player_footstep'}
def one(o,again=False):
    t=time.time(); mid,pre=where(o)
    try:
        from awpy import Demo
        once(); d=Demo(here(o)); d.parse(events=[e for e in d.default_events if e not in SKIP],player_props=PROPS); mp=d.header['map_name']; out=f'trim/{mid}/{pre}{mp}'; os.makedirs(out+'.part',exist_ok=True)
        for n in('ticks','rounds','kills','damages','grenades','smokes','infernos','bomb'):
            x=getattr(d,n); x=x.drop([c for c in x.columns if c in DROP])
            if n=='grenades': x=x.drop_nulls(['X','Y','Z'])
            x.write_parquet(f'{out}.part/{n}.parquet',compression='zstd',compression_level=6)
        r=d.rounds; k=d.kills.select('tick','victim_steamid').rows()
        json.dump(dict(header=d.header,src=o['src'],path=o['path'],event=o['event'],stars=o['stars'],mid=o['mid'],map=mp,rounds=r.height,patched=again,players=sorted(str(s) for s in d.ticks['steamid'].unique()),print=hashlib.sha1(json.dumps([b for _,b in k]).encode()).hexdigest()),open(out+'.part/header.json','w'))      # the order of deaths tells the same match apart from another
        import shutil
        if os.path.exists(out): shutil.rmtree(out)
        os.replace(out+'.part',out); return o['path'],None,round(time.time()-t,1)
    except BaseException as e:
        if not again: patch(); return one(o,True)
        return o['path'],repr(e)[:300],round(time.time()-t,1)
if __name__=='__main__':
    L=json.load(open('fetch_list.json')); done=set(open('trim_done.txt').read().split('\n')) if os.path.exists('trim_done.txt') else set(); bad=set(l.split('\t')[0] for l in open('trim_bad.txt')) if os.path.exists('trim_bad.txt') else set(); t0=time.time(); n=0; busy={}; BY={o['path']:o for o in L}
    with ProcessPoolExecutor(int(os.environ.get('NW','4')),max_tasks_per_child=1) as ex:
        while True:
            todo=[o for o in L if o['path'] not in done and o['path'] not in bad and o['path'] not in busy and here(o)]; todo.sort(key=lambda o:here(o).startswith('dem/')); slow=sum(1 for p in busy if here(BY[p]) and here(BY[p]).startswith('dem/')); NW=int(os.environ.get('NW','4'))
            if quiet(): todo=[]; time.sleep(20)
            for o in [o for o in todo if here(o).startswith('fast/')][:NW+1-len(busy)]+([o for o in todo if here(o).startswith('dem/')][:max(0,2-slow)] if len(busy)<=NW else []): busy[o['path']]=ex.submit(one,o)
            for p in [p for p,f in busy.items() if f.done()]:
                _,e,s=busy.pop(p).result(); n+=1
                if e: bad.add(p); open('trim_bad.txt','a').write(p+'\t'+e+'\n')
                else: done.add(p); open('trim_done.txt','a').write(p+'\n')
                if e or n%20==0: print(time.strftime('%H:%M'),n,'read this run,',len(done),'of',len(L),f'{(time.time()-t0)/n:.1f} s each',e or '',flush=True)
            if not busy and not todo and not quiet() and os.path.exists('fetch.log') and open('fetch.log').read().rstrip().endswith('finished'): break
            time.sleep(1)
    print('finished, bad',len(bad),flush=True)
