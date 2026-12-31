"""Numbered radar sheets for naming places. Usage (from F:/cs2-data): python code/namesheet.py <map ...>  ->  data/areas/<map>-*.png and data/areas/<map>-facts.json"""
import sys; sys.path.insert(0,'code')
from contacts_places import places
import json, os
from PIL import Image, ImageDraw, ImageFont
S=json.load(open('data/site2.json')); W='C:/Users/Chris/Desktop/cs2/'
F=lambda n:ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',n)
old=json.loads(open(W+'data.js',encoding='utf8').read()[len('window.OPENING_BOOK='):].rstrip().rstrip(';'))['maps']
import numpy as np
for m in sys.argv[1:] or [k[3:] for k in S]:
    M=S['de_'+m]; ov=M['ov']; pf=places('de_'+m); facts=dict(map=m,targets=[],origins=[],positions={}); px=lambda p:((p[0]-ov['x'])/ov['s'],(ov['y']-p[1])/ov['s'])
    for kind,col in (('targets',(255,196,60)),('origins',(120,220,255))):
        P=M[kind]; zone=pf(np.array(P)); lows=[ov['low'] is not None and p[2]<ov['low'] for p in P]
        for lv in ([0,1] if any(lows) else [0]):
            im=Image.open(f"{W}assets/{m}-{'lower' if lv else 'radar'}.png").convert('RGBA'); bg=Image.new('RGBA',im.size,(20,22,26,255)); bg.alpha_composite(im); bg=bg.resize((2048,2048)); d=ImageDraw.Draw(bg)
            for i,p in enumerate(P):
                if lows[i]!=bool(lv): continue
                x,y=px(p); x*=2; y*=2; d.ellipse([x-17,y-17,x+17,y+17],fill=col,outline=(0,0,0)); d.text((x,y),str(i),font=F(20),fill=(0,0,0),anchor='mm')
            bg.convert('RGB').save(f"data/areas/{m}-{kind}{'-lower' if lv else ''}.png")
        for i,p in enumerate(P):
            ls=[l for l in M['lineups'] if l[kind[:-1]]==i]; near=sorted(((np.linalg.norm(np.subtract(o['land' if kind=='targets' else 'stand'],p)),o['name'],o['where']) for o in old['de_'+m]['lineups']),key=lambda a:a[0])[:2]
            facts[kind].append(dict(i=i,xyz=p,game_zone=zone[i],lineups=len(ls),types=sorted({l['type'] for l in ls}),sides=sorted({l['side'] for l in ls}),spawn=any(l['spawn'] for l in ls) if kind=='origins' else None,old_names_nearby=[a[1] for a in near if a[0]<120]))
    for sd in('ct','t'):
        for i,p in enumerate(M['sides'][sd]['pos']): facts['positions'][f'{sd}-{p["c"]}']=dict(xyz=[round(p[k]) for k in 'xyz'],yaw=round(p['yaw']),game_zone=p['place'],first_enemy_usually_in=p['sees'],enemy_xyz=[round(v) for v in p['enemy'][:3]],median_seconds=round(p['t']),distance=round(p['dist']))
    # positions with a line towards the enemy
    lows={ov['low'] is not None and p['z']<ov['low'] for sd in('ct','t') for p in M['sides'][sd]['pos']}
    for lv in sorted(lows):
        im=Image.open(f"{W}assets/{m}-{'lower' if lv else 'radar'}.png").convert('RGBA'); bg=Image.new('RGBA',im.size,(20,22,26,255)); bg.alpha_composite(im); bg=bg.resize((2048,2048)); d=ImageDraw.Draw(bg)
        for sd,col in(('ct',(110,170,255)),('t',(255,180,60))):
            for p in M['sides'][sd]['pos']:
                if (ov['low'] is not None and p['z']<ov['low'])!=lv: continue
                x,y=[2*v for v in px((p['x'],p['y']))]; a,b=[2*v for v in px(p['enemy'])]; d.line([x,y,a,b],fill=col,width=4); d.ellipse([a-7,b-7,a+7,b+7],fill=(255,60,60)); d.rounded_rectangle([x-34,y-17,x+34,y+17],8,fill=col,outline=(0,0,0)); d.text((x,y),f"{sd}-{p['c']}",font=F(20),fill=(0,0,0),anchor='mm')
        bg.convert('RGB').save(f"data/areas/{m}-positions{'-lower' if lv else ''}.png")
    json.dump(facts,open(f'data/areas/{m}-facts.json','w'),indent=0); print(m,len(facts['targets']),len(facts['origins']),len(facts['positions']))
