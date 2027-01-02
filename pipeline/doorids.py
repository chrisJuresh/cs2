"""Lineups near a door or window that doorcheck.py has not thrown yet. Usage: python code/doorids.py <map> <door|glass|again>   (again: missed with it shut, so try every state)"""
import json,sys
m,k=sys.argv[1:]; N=json.load(open('data/capture/doornear.json')); S=json.load(open('data/capture/doorstate.json')); R=json.load(open('data/capture/results.json')); T={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']}
lim=lambda i:60 if T[i]['type'] in('smoke','molotov') else 100
I=[i for i in N if i in T and R.get(i,{}).get('ok')]
if k=='again': print(','.join(i for i in I if i in S and N[i][0].startswith('prop_door') and 'toward' not in S[i] and (S[i].get('shut') or 9999)>lim(i)))
else: print(','.join(i for i in I if i not in S and N[i][0].startswith('prop_door')==(k=='door')))
