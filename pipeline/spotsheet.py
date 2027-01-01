"""Radar sheets and facts for naming the spots buys.py added (numbers from 100). Usage (from F:/cs2-data): python code/spotsheet.py <repo folder>  ->  data/areas/<map>-new.png and <map>-new.json"""
import sys; sys.path.insert(0,'code')
import json, math
from PIL import Image, ImageDraw, ImageFont
F=lambda n:ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',n); W=sys.argv[1].rstrip('/\\')+'/'; B=json.load(open('data/buys.json')); S=json.load(open('data/site3.json')); n=0
for mk,M in B.items():
    m=mk[3:]; ov=S[mk]['ov']; N=json.load(open(f'data/names2/{m}.json',encoding='utf8')); px=lambda x,y:((x-ov['x'])/ov['s']*2,(ov['y']-y)/ov['s']*2); facts={}; pts=[]
    for sd,col in(('ct',(110,170,255)),('t',(255,180,60))):
        old=S[mk]['sides'][sd]['pos']
        for p in old: pts.append((sd,p['c'],p,(150,155,165)))
        for p in M[sd]['extra']:
            pts.append((sd,p['c'],p,col)); n+=1; near=sorted((round(math.dist((p['x'],p['y'],p['z']),(q['x'],q['y'],q['z']))),N['positions'][f"{sd}-{q['c']}"]['name'],round(q['yaw'])) for q in old)[:3]; on=[b for b,v in M[sd]['buys'].items() if any(q['c']==p['c'] for q in v['pos'])]
            org=sorted((round(math.dist((p['x'],p['y'],p['z']),q)),N['origins'][i]) for i,q in enumerate(S[mk]['origins']))[:3]; land=sorted((round(math.dist(p['enemy'][:3],q)),N['targets'][i]) for i,q in enumerate(S[mk]['tpos'] if 'tpos' in S[mk] else S[mk]['targets']))[:3]
            sees={}
            for v in M[sd]['buys'].values():
                for q in v['pos']:
                    if q['c']==p['c']:
                        for a,s in q['sees']: sees[a]=round(sees.get(a,0)+s*q['n_player'],1)
            facts[f"{sd}-{p['c']}"]=dict(xyz=[round(p[k]) for k in 'xyz'],yaw=round(p['yaw']),game_zone=p['place'],used_on=on,first_enemy_in=sorted(sees.items(),key=lambda a:-a[1])[:3],enemy_xyz=[round(v) for v in p['enemy'][:3]],named_throwing_spots_nearby=org,named_places_by_the_enemy=land,positions_already_named_nearby=near,seconds=round(p['t']))
    for lv in sorted({ov['low'] is not None and p['z']<ov['low'] for _,c,p,_ in pts if c>=100}):
        im=Image.open(f"{W}assets/{m}-{'lower' if lv else 'radar'}.png").convert('RGBA'); bg=Image.new('RGBA',im.size,(20,22,26,255)); bg.alpha_composite(im); bg=bg.resize((2048,2048)); d=ImageDraw.Draw(bg)
        for sd,c,p,col in sorted(pts,key=lambda a:a[1]):
            if (ov['low'] is not None and p['z']<ov['low'])!=lv: continue
            x,y=px(p['x'],p['y']); a,b=px(*p['enemy'][:2])
            if c>=100: d.line([x,y,a,b],fill=col,width=4); d.ellipse([a-7,b-7,a+7,b+7],fill=(255,60,60))
            d.rounded_rectangle([x-36,y-16,x+36,y+16],8,fill=col,outline=(0,0,0)); d.text((x,y),f'{sd}-{c}',font=F(18),fill=(0,0,0),anchor='mm')
        bg.convert('RGB').save(f"data/areas/{m}-new{'-lower' if lv else ''}.png")
    json.dump(dict(map=m,new_positions=facts,all_named_positions={k:v for k,v in N['positions'].items()}),open(f'data/areas/{m}-new.json','w'),indent=0); print(m,len(facts))
print(n,'new spots')
