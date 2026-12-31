"""Contact sheets of the where-to-stand or look-down pictures of one map. Usage: python code/sheet.py <site> <map> <stand|ground>  -> check/sheet/<map>_<kind>_<n>.png"""
import sys,glob,os
from PIL import Image,ImageDraw
site,m,kind=sys.argv[1:4]; F=sorted(f for f in glob.glob(f'{site}/img/{m}/*-{kind}.webp') if not os.path.basename(f).startswith('pos-')); os.makedirs('check/sheet',exist_ok=True)
for s in range(0,len(F),56):
    S=Image.new('RGB',(1920,1080)); d=ImageDraw.Draw(S)
    for k,f in enumerate(F[s:s+56]):
        x,y=k%8*240,k//8*154; S.paste(Image.open(f).resize((240,135)),(x,y+16)); d.text((x+3,y+3),os.path.basename(f)[len(m)+1:-len(kind)-6],fill=(255,255,255))
    S.save(f'check/sheet/{m}_{kind}_{s//56}.png')
print(m,kind,len(F),'on',-(-len(F)//56),'sheets')
