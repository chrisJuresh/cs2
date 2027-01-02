"""First, throw and landing frames of chosen clips, for checking by eye. Usage (from F:/cs2-data): python code/eye.py <site folder> <idfile> <out prefix>   ->  check/<prefix>_0.png, _1.png ..."""
import sys,io,subprocess; from PIL import Image,ImageDraw
from concurrent.futures import ThreadPoolExecutor
site,f,pre=sys.argv[1:4]; ids=open(f).read().split(); W,H=300,169
def one(i):
    p=f"{site}/clips/{i.split('-')[0]}/{i}.mp4"; d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout or 0); S=Image.new('RGB',(W*4,H))
    for k,t in enumerate((.05,d*.3,d-1.3,d-.15)):
        b=subprocess.run(['ffmpeg','-loglevel','error','-ss',f'{max(0,t):.2f}','-i',p,'-frames:v','1','-vf',f'scale={W}:{H}','-f','image2pipe','-c:v','png','-'],capture_output=True).stdout
        if b: S.paste(Image.open(io.BytesIO(b)),(k*W,0))
    ImageDraw.Draw(S).text((4,3),f'{i} {d:.1f}s',fill=(255,60,60)); return S
with ThreadPoolExecutor(6) as ex: R=list(ex.map(one,ids))
for n in range(0,len(R),22):
    P=R[n:n+22]; S=Image.new('RGB',(W*8+10,H*11))
    for k,r in enumerate(P): S.paste(r,((k%2)*(W*4+10),k//2*H))
    S.save(f'check/{pre}_{n//22}.png'); print(f'check/{pre}_{n//22}.png',len(P))
