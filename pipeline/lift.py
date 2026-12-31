"""How much of a jump each pro throw really carried: upward speed left over once the aim's own share is taken out."""
import json,math,numpy as np
def lift(l):
    p=np.array(l['path'],float).reshape(-1,3); dt=l['fly']/(len(p)-1); vz=(p[1]-p[0])[2]/dt+160*dt
    aim=math.radians(-(l['pitch']-(90-abs(l['pitch']))/9)); s=675*(.7*{'left':1,'both':.5,'right':0}[l['btn']]+.3)
    return (vz-math.sin(aim)*s)/1.25
