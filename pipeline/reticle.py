"""Photograph the lineup reticle the game shows while a grenade is held: the same patch of sky with it on and off, so the difference is the reticle alone.
Usage (from F:/cs2-data, CS2 open on any map): python code/reticle.py   -> check/reticle_on.png, _off.png, _diff.png, and the settings it found in check/reticle.txt"""
import sys; sys.path.insert(0,'code')
import cs2,time,subprocess,re,os
import numpy as np
from PIL import Image
from capture import team,noclip,SLOT,SETUP
c=cs2.attach(); team(c,'t'); f=open('check/reticle.txt','w',encoding='utf8')
found=[l for q in('grenadecrosshair','drawhud','crosshair') for l in c.ask('find '+q,wait=1)]; f.write('\n'.join(found)+'\n'); f.close()
K=['smoke','fire','flash','explosive','decoy']; on=lambda v:c('; '.join(f'cl_grenadecrosshair_{k} {v}' for k in K))
was={k:next((m[1] for l in found for m in [re.search(rf'cl_grenadecrosshair_{k}\W+(?:=\W*)?(\w+)',l)] if m),None) for k in K}; print('before',was)
c('cl_grenadecrosshairdelay 0; cl_drawhud 1; r_drawviewmodel 0'); noclip(c,True); c('setpos 0 0 3500; setang -75 40 0'); time.sleep(.5); c(SLOT['smoke']); time.sleep(1.2)
S={}
for name,v in(('on',1),('off',0)):
    on(v); time.sleep(.3); c('+attack'); time.sleep(1.6); p=cs2.record('check/reticle.mkv',q=8); time.sleep(1.2); cs2.stop(p)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-sseof','-0.4','-i','check/reticle.mkv','-frames:v','1',f'check/reticle_{name}.png']); S[name]=np.asarray(Image.open(f'check/reticle_{name}.png').convert('RGB')).astype(int)
    c('slot3'); time.sleep(.3); c('-attack'); time.sleep(.3); c(SLOT['smoke']); time.sleep(1)          # put it away with the pin in, nothing thrown
on(1); noclip(c,False); c(*SETUP); d=np.abs(S['on']-S['off']).max(2); Image.fromarray(np.clip(d*3,0,255).astype('uint8')).save('check/reticle_diff.png'); y,x=np.nonzero(d>25); print('size',S['on'].shape,'changed pixels',len(x),'box',x.min() if len(x) else None,y.min() if len(y) else None,x.max() if len(x) else None,y.max() if len(y) else None)
