"""Put just-computed where-to-stand cameras for some lineups into the map's file, keeping the ones already filmed for the rest. Usage: python code/addcams.py <map> <folder with the files from before> ids,comma"""
import json,sys
m,old,ids=sys.argv[1],sys.argv[2],set(sys.argv[3].split(','))
for k in('stand','touch'):
    p=f'data/capture/{m}_{k}.json'; b=json.load(open(p)); a=json.load(open(f'{old}/{m}_{k}.json')); b.update({i:v for i,v in a.items() if i not in ids}); json.dump(b,open(p,'w')); print(m,k,len(b),'new',len([i for i in ids if i in b]))
