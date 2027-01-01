"""How much there is to line up on in each look-down picture: clear edges near the crosshair, leaving out the player's own legs. Low = plain sand or road.
Usage (from F:/cs2-data): python code/plain.py <site> <map>...   -> data/capture/plain_<map>.json"""
import sys,glob,os,json
import numpy as np
from PIL import Image,ImageFilter
from concurrent.futures import ThreadPoolExecutor
Y,X=np.mgrid[0:180,0:320]; legs=(Y>62)&(X>45)&(X<205); keep=~legs; keep[:4]=keep[-4:]=False; keep[:,:4]=keep[:,-4:]=False
def score(f):
    a=np.asarray(Image.open(f).convert('L').resize((320,180),Image.BOX).filter(ImageFilter.GaussianBlur(1.6)),float); a=a/max(25,np.median(a[keep]))
    gy,gx=np.gradient(a); g=np.hypot(gx,gy); return round(float((g[keep]>.03).mean())*100,1)          # share of the ground that is a clear edge, judged against its own brightness
for m in sys.argv[2:]:
    F=sorted(glob.glob(f'{sys.argv[1]}/img/{m}/{m}-*-ground.webp'))
    with ThreadPoolExecutor(3) as ex: S=dict(zip([os.path.basename(f)[:-12] for f in F],ex.map(score,F)))
    json.dump(S,open(f'data/capture/plain_{m}.json','w')); v=sorted(S.values()); print(m,len(v),'percentiles 5/10/25/50:',[v[int(len(v)*q)] for q in(.05,.1,.25,.5)] if v else '')
