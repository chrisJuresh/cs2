"""Positions are shared by their number (#nuke/ct/positions/c208), and a recount can give a place another one. Notes which number each old one became, for bybuy.py to put in the site data ("was").
Usage (from F:/cs2-data), after a recount: python code/moved.py <data.js that is live> <new data.js>  ->  data/moved.json {"nuke|ct": {"102": 208}}; then run bybuy.py again"""
import json,math,os,sys
F='data/moved.json'; FAR=320      # a place that is gone opens the nearest one, up to here
def load(f): s=open(f,encoding='utf8').read(); return json.loads(s[s.index('=')+1:].rstrip().rstrip(';'))['maps']
if __name__=='__main__':
    O,N=load(sys.argv[1]),load(sys.argv[2]); W=json.load(open(F)) if os.path.exists(F) else {}; gone=[]
    for m in O:
        for sd,S in O[m]['sides'].items():
            new={p['c']:p for p in N[m]['sides'][sd]['pos']+N[m]['sides'][sd]['extra']}; w=W.setdefault(f'{m[3:]}|{sd}',{}); d=lambda a,b:math.dist([a[k] for k in 'xyz'],[b[k] for k in 'xyz'])
            for p in S['pos']+S.get('extra',[]):
                olds={p['c'],*p.get('was',[]),*([int(p['pic'].split('-')[2])] if p.get('pic') else []),*(int(a) for a,b in w.items() if b==p['c'])}; q=min(new.values(),key=lambda q:d(p,q)); to=p['c'] if p['c'] in new and d(p,new[p['c']])<160 else q['c'] if d(p,q)<=FAR else None
                if to is None: gone.append((m,sd,p['c'],p['name'])); continue
                for c in olds: w.pop(str(c),None); w.update({str(c):to} if c!=to and c not in new else {})
    json.dump({k:v for k,v in W.items() if v},open(F,'w')); print(sum(map(len,W.values())),'numbers lead on, nowhere to go:',gone)
