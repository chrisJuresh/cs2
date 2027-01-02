"""Which real round each position clip shows now, so every one can be filmed again the smooth way with the enemy walking. Usage: python code/lagjobs.py <map> plain|smoke -> keys for capture_pos.py (TAKES=...), only those with a clip on the site"""
import json,sys,os,glob
m,how=sys.argv[1:3]; P=json.load(open('data/capture/pos_pick.json')); A=json.load(open('data/capture/paths.json')); S=json.load(open('data/capture/paths_smoke.json')); new={(x['map'],x['id']) for x in json.load(open('next/to_film.json'))['spots']}
H={os.path.basename(f)[:-9] for f in glob.glob(f'site/clips/{m}/pos-*-view.mp4')}; U=json.load(open('data/capture/pos_smoke.json')); out=[]
for i in sorted(H):
    if (m,i) in new: continue
    if f'{m}|{i}' in U:
        if how=='smoke': out.append(i[4:].replace('-',':'))
    elif how=='plain':
        k=P.get(f'{m}|{i}',0)
        if f'{m}|{i}'+(f'@{k}' if k else '') in A: out.append(f'{i}@{k}')
        else: print('no path for',i,k,file=sys.stderr)
print(','.join(out))
