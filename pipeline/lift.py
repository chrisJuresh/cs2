"""What the thrower was really doing, read back from the grenade: throw velocity is aim x power + 1.25 x the player's own velocity."""
import math,numpy as np
def own(l):
    """the player's own velocity as the grenade left the hand"""
    p=np.array(l['path'],float).reshape(-1,3); dt=l['fly']/(len(p)-1); v=(p[1]-p[0])/dt; v[2]+=160*dt
    a=math.radians(-(l['pitch']-(90-abs(l['pitch']))/9)); b=math.radians(l['yaw']); s=675*(.7*{'left':1,'both':.5,'right':0}[l['btn']]+.3)
    return (v-np.array([math.cos(a)*math.cos(b)*s,math.cos(a)*math.sin(b)*s,math.sin(a)*s]))/1.25
def lift(l): return float(own(l)[2])
def pace(l): return float(np.hypot(*own(l)[:2]))
def speed_from(l,v0,u,up=0):
    """how fast the player ran along u, from the grenade's total speed"""
    a=math.radians(-(l['pitch']-(90-abs(l['pitch']))/9)); b=math.radians(l['yaw']); s=675*(.7*{'left':1,'both':.5,'right':0}[l['btn']]+.3)
    A=np.array([math.cos(a)*math.cos(b)*s,math.cos(a)*math.sin(b)*s,math.sin(a)*s+1.25*up]); U=np.array([u[0],u[1],0]); d=float(A@U); q=d*d-float(A@A)+v0*v0
    return (math.sqrt(q)-d)/1.25 if q>0 else 0.
def settle(l,run,want):
    """The throw as it was really made. The demo's own labels are read a moment early: a jump that began beside the throw gives it no lift, and a pro marked as standing or walking may be running by the time it leaves the hand."""
    if l['jump'] and lift(l)<70 and want['z0']-l['stand'][2]<88:
        l={**l,'jump':False,'air':False}; want={**want,'airticks':0}
    burst=not run or run.get('burst')                                       # set off from standing and threw while still speeding up
    if not run and want.get('rel_speed',0)>60:
        o=own(l); d=math.degrees(math.atan2(o[1],o[0])); off=(d-l['yaw']+180)%360-180
        if abs(off)<20: u=[math.cos(math.radians(d)),math.sin(math.radians(d))]; run=dict(dir=u,speed=min(250,speed_from(l,want['v0'],u,max(0,lift(l)) if l['jump'] else 0)),keys='forward',yaw=d,off=0.,clean=True,burst=True)
    if run and not (l['move']=='stand' and l.get('air')) and run['speed']>=60: l={**l,'move':'run' if run['speed']>=140 or burst else 'walk','dir':run['keys']}
    return l,run,want
