"""How fast and which way was the player moving when the grenade left the hand? A grenade leaves at (aim direction x throw speed) + 1.25 x player velocity,
so the first stretch of its flight gives the player's velocity exactly, even where the 8 Hz track is too coarse. -> data/capture/runups.json"""
import json, math, numpy as np
D=json.load(open('data/site2.frozen.json')); old=json.load(open('data/capture/runups.json')); W=json.load(open('data/capture/release.json')); S={'left':1,'both':.5,'right':0}
KEYS=['forward','forward-left','left','back-left','back','back-right','right','forward-right']; out={}; dv=[]; da=[]; st=[]; off=[]; hit=0
for m,M in D.items():
    for l in M['lineups']:
        w=W[l['id']]; p=l['pitch']-(90-abs(l['pitch']))*10/90; a,b=math.radians(p),math.radians(l['yaw']); sp=675*(.7*S[l['btn']]+.3)
        thr=np.array([math.cos(a)*math.cos(b),math.cos(a)*math.sin(b)])*sp; q=np.array(l['path'][:6],float); v=(q[3:5]-np.array([w['x0'],w['y0']]))/((6)/64) if len(l['path'])>=6 else thr
        pv=(v-thr)/1.25; n=float(np.hypot(*pv))
        if l['move']=='stand': st.append(n); continue
        o=old.get(l['id']); u=pv/max(n,1)
        if abs(n-w['rel_speed'])>40 or n>262:            # it hit something straight away, so use the track
            hit+=1
            if not o: continue
            u=np.array(l['stand'][:2])-np.array(o['start'][:2]); u=u/np.hypot(*u); n=w['rel_speed']
        dv.append(n-w['rel_speed'])
        if o and o['speed']>60: x=np.array([l['stand'][0]-o['start'][0],l['stand'][1]-o['start'][1]]); da.append(abs((math.degrees(math.atan2(*x[::-1])-math.atan2(*u[::-1]))+180)%360-180))
        mv=math.degrees(math.atan2(u[1],u[0])); rel=(mv-l['yaw']+180)%360-180; k=round(rel/45); off.append(abs(rel-k*45)); d=o['dist'] if o else 0
        out[l['id']]=dict(dir=[float(x) for x in u],speed=round(n),track=w['rel_speed'],keys=KEYS[k%8],yaw=round((mv-k*45+180)%360-180,2),off=round(rel-k*45,1),old=o)
json.dump(out,open('data/capture/runups2.json','w'))
P=lambda x:np.percentile(x,[10,50,90]).round(1)
print('standing throws, leftover speed (should be ~0)',P(st)); print('moving: flight speed minus tracked speed',P(dv)); print('direction differs from track by',P(da)); print('off-key angle',P(off),len(out),'from the track',hit)
