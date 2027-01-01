"""Draw the game's lineup reticle as an SVG. Measured from a 1920x1080 picture of the game: the ticks are 10 degrees apart, seen through the game's 16:9 view (106.26 degrees wide).
Usage: python code/reticle_svg.py <out.svg>"""
import sys,math
F=720; cx,cy=961,540; C='#3f6'
T=lambda k: F*math.tan(math.radians(10*k))
p=[f'M0 {cy}H1920',f'M{cx} 0V1080']; t=[]
for k in range(-5,6):
    if k: x=round(cx+T(k),1); h=12 if abs(k)<3 else 14; p.append(f'M{x} {cy-h}v{2*h}'); t.append(f'<text x="{x}" y="570" text-anchor="middle">{k}x</text>')
for k in range(-3,4):
    if k: y=round(cy-T(k),1); p.append(f'M{cx-12} {y}h24'); t.append(f'<text x="{cx+18}" y="{y+5}">{k}y</text>')
d=''.join(p)
open(sys.argv[1],'w',encoding='utf8',newline='\n').write(f'<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080"><path d="{d}" stroke="#000" stroke-opacity=".45" stroke-width="4"/><path d="{d}" stroke="{C}" stroke-width="2"/><g fill="{C}" stroke="#000" stroke-opacity=".45" stroke-width="3" paint-order="stroke" font-family="Arial,sans-serif" font-size="15">{"".join(t)}</g></svg>\n')
