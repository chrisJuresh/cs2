"""Film the where-to-stand pictures that came out badly again, from up to three viewpoints each, and lay them out to choose from.
Usage (from F:/cs2-data): python code/standredo.py film [map] | sheet      ids from data/capture/stand_redo.json or LIST=, films named SET= (standredo); pictures in check/redo<viewpoint>/"""
import sys,json,os,subprocess,collections
B=json.load(open(os.environ.get('LIST','data/capture/stand_redo.json'))); G=collections.defaultdict(list)
for i in B: G[i.split('-')[0]].append(i)
if sys.argv[1]=='film':
    for m,ids in G.items():
        if len(sys.argv)>2 and m!=sys.argv[2]: continue
        for n in range(3):
            e=dict(os.environ,IDS=','.join(ids),CAM=str(n+int(os.environ.get('OFF',0))),TAG=f"{os.environ.get('SET','standredo')}{n}_{m}",**({'NOLOAD':'1'} if n or os.environ.get('NOLOAD') else {})); e.pop('GROUND',None)
            r=subprocess.run([sys.executable,'code/stands.py',m],env=e,capture_output=True,text=True); print(m,n,(r.stdout.strip().splitlines() or ['?'])[-1],r.stderr[-200:],flush=True)
else:
    from PIL import Image,ImageDraw
    for m,ids in G.items():
        for n in range(3): subprocess.run([sys.executable,'code/stands.py',m,'cut',f'check/redo{n}'],env=dict(os.environ,TAG=f"{os.environ.get('SET','standredo')}{n}_{m}"),capture_output=True)
    for s in range(0,len(B),8):
        S=Image.new('RGB',(1920,1160)); d=ImageDraw.Draw(S)
        for k,i in enumerate(B[s:s+8]):
            for n in range(3):
                x,y=k%2*960+n*320,k//2*290; f=f"check/redo{n}/img/{i.split('-')[0]}/{i}-stand.webp"
                if os.path.exists(f): S.paste(Image.open(f).resize((318,179)),(x,y+16))
                d.text((x+3,y+3),f'{i}  view {n}',fill=(255,255,255))
        S.save(f'check/sheet/{os.environ.get('SET','standredo')}_{s//8}.png')
    print(len(B),'lineups on',-(-len(B)//8),'sheets')
