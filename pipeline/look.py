"""Contact sheet: for each lineup, frames at aim, release, +0.4s, camera arrival, end"""
import sys;sys.path.insert(0,'code');import json,subprocess,sync,os
from PIL import Image,ImageDraw
t=sys.argv[1];L=json.load(open(f'data/capture/{t}_log.json'));f=f'data/capture/{t}.mkv';t0,sh,err,dur=sync.offset(f,L);print('offset ok share %.2f'%sh,err,'dur %.0f'%dur,'logged',len(L))
L=[e for e in L if 'rel' in e]; A=int(sys.argv[2]) if len(sys.argv)>2 else 0; L=L[A:A+7]
W,H=384,216; S=Image.new('RGB',(W*5,H*len(L))); dr=ImageDraw.Draw(S); P=[]
for i,e in enumerate(L):
    T=[e['aim']+.3,e['rel']-.03,e['rel']+.35,(e.get('cam') or e['land']-.3)+.1,e['end']-.1]
    for j,x in enumerate(T):
        o=f'data/capture/_f{i}_{j}.png'; P.append((subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',f'{x-t0:.3f}','-i',f,'-frames:v','1','-vf',f'scale={W}:{H}',o]),o,i,j,e['id']))
    if len(P)%10==0: [p[0].wait() for p in P]
for p,o,i,j,n in P:
    p.wait()
    if os.path.exists(o): S.paste(Image.open(o),(j*W,i*H)); os.remove(o)
    if j==0: dr.text((6,i*H+4),n,fill=(255,60,60))
S.save(f'data/capture/{t}_sheet{A}.png')
