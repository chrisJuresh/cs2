"""Contact sheet of a blockfilm recording. Usage: python code/blocklook.py <tag>"""
import sys; sys.path.insert(0,'code')
import json,subprocess,sync,io
from PIL import Image,ImageDraw
tag=sys.argv[1]; L=json.load(open(f'data/capture/{tag}_log.json')); t0=sync.cached(tag); S=Image.new('RGB',(7*360,len(L)*203)); d=ImageDraw.Draw(S)
for r,e in enumerate(L):
    T=[e['aim']+.3,e['cam']+.15,e['burst']+1,e['pop']-.5,e['pop']+.3,e['pop']+1.6,(e.get('main') or e['end'])+.8]
    for k,t in enumerate(T):
        b=subprocess.run(['ffmpeg','-loglevel','error','-ss',f'{t-t0:.3f}','-i',f'data/capture/{tag}.mkv','-frames:v','1','-vf','scale=360:203','-f','image2pipe','-c:v','png','-'],capture_output=True).stdout
        S.paste(Image.open(io.BytesIO(b)),(k*360,r*203)); d.text((k*360+4,r*203+2),f"{e['view']} {t-e['rel']:+.1f}",fill=(255,60,60))
S.save(f'check/{tag}.png')
