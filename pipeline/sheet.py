"""Agent review sheets: aim (with cross) | zoom | stand | radar crop, 3 lineups per image."""
import json,sys,os
from PIL import Image,ImageDraw,ImageFont
from concurrent.futures import ThreadPoolExecutor
site=json.load(open('data/site.json')); I='C:/Users/Chris/Desktop/cs2/img/'; A='C:/Users/Chris/Desktop/cs2/assets/'
F=ImageFont.truetype('arialbd.ttf',22); f2=ImageFont.truetype('arial.ttf',17)
COL=dict(smoke=(215,225,230),molotov=(244,112,63),flash=(255,240,120),he=(134,211,131))
def radar(m,low=False,size=1024):
    b=Image.new('RGB',(1024,1024),(12,18,20)); r=Image.open(A+m+('-lower' if low else '-radar')+'.png').convert('RGBA').resize((1024,1024)); b.paste(r,(0,0),r); return b
def cross(im,n=16):
    d=ImageDraw.Draw(im); w,h=im.size; d.line((w/2-n,h/2,w/2+n,h/2),fill=(45,255,106),width=3); d.line((w/2,h/2-n,w/2,h/2+n),fill=(45,255,106),width=3); return im
def go(mk):
    M=site['maps'][mk]; m=mk[3:]; o=M['ov']; out=f'data/sheets/{m}'; os.makedirs(out,exist_ok=True); px=lambda x,y:((x-o['x'])/o['s'],(o['y']-y)/o['s'])
    rs={False:radar(m),True:radar(m,True) if o['low'] is not None else None}
    for s in('ct','t'):
        for low in ([False,True] if o['low'] is not None else [False]):
            b=rs[low].copy(); d=ImageDraw.Draw(b)
            for i,p in enumerate(M['sides'][s]['pos']):
                if o['low'] is not None and (p['z']<o['low'])!=low: continue
                x,y=px(p['x'],p['y']); d.ellipse((x-17,y-17,x+17,y+17),fill=(121,184,236) if s=='ct' else (236,181,83)); d.text((x,y),str(i+1),fill=(0,0,0),font=F,anchor='mm')
            b.save(f"{out}/positions-{s}{'-lower' if low else ''}.png")
        P=M['sides'][s]['pos']; W=Image.new('RGB',(1280,250*len(P)),(20,28,31)); d=ImageDraw.Draw(W)
        for i,p in enumerate(P):
            for j,k in enumerate(('stand','view')): W.paste(Image.open(f"{I}{m}/pos-{s}-{p['c']}-{k}.webp").convert('RGB').resize((436,245)),(400+j*440,i*250))
            d.text((10,i*250+10),f"{s.upper()} position {i+1}",font=F,fill='white'); d.text((10,i*250+44),f"game zone: {p['place']}\nxyz {p['x']:.0f} {p['y']:.0f} {p['z']:.0f}",font=f2,fill='white')
        W.save(f'{out}/posviews-{s}.jpg',quality=85)
    L=M['lineups']
    for a in range(0,len(L),3):
        W=Image.new('RGB',(1560,3*400),(20,28,31)); d=ImageDraw.Draw(W)
        for i,l in enumerate(L[a:a+3]):
            y=i*400; d.text((8,y+4),f"{l['id']}  {l['type'].upper()}  {'JUMP ' if l['jump'] else ''}{l['move']} {l['btn']}  stand zone {l['stand_place']} -> lands {l['land_place']}  land xyz {l['land'][0]:.0f} {l['land'][1]:.0f} {l['land'][2]:.0f}",font=f2,fill='white')
            b=f"{I}{m}/{l['id']}-"
            W.paste(cross(Image.open(b+'aim.webp').convert('RGB').resize((654,368))),(0,y+28)); W.paste(cross(Image.open(b+'zoom.webp').convert('RGB').resize((368,368))),(658,y+28))
            W.paste(Image.open(b+'stand.webp').convert('RGB').resize((654,368)).crop((143,0,511,368)),(1030,y+28))
            low=o['low'] is not None and l['land'][2]<o['low']; r=rs[low].copy(); dd=ImageDraw.Draw(r); pts=[px(l['path'][k],l['path'][k+1]) for k in range(0,len(l['path']),3)]; dd.line(pts,fill=COL[l['type']],width=5); x,yy=pts[-1]; dd.ellipse((x-18,yy-18,x+18,yy+18),outline=COL[l['type']],width=5); x0,y0=px(*l['stand'][:2]); dd.ellipse((x0-9,y0-9,x0+9,y0+9),fill=(255,60,60))
            W.paste(r.resize((156,156)),(1402,y+28))
        W.save(f'{out}/lineups-{a//3:02d}.jpg',quality=84)
    return m,len(L),len(os.listdir(out))
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(5) as ex: [print(*r) for r in ex.map(go,site['maps'])]
