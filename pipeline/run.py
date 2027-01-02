"""Steer a bot along a pro's path with nothing but the movement keys, by knowing how the game speeds up, slows down and turns a runner. Used by capture_pos.py."""
import numpy as np
TOP,WALK,FRICTION,ACCEL,STOP=240,.52,5.2,5.5,80          # running speed with a pistol; the game's own movement settings
WAYS=[(0,0)]+[(f,s) for f in(1,0,-1) for s in(1,0,-1) if f or s]
def step(x,v,yaw,w,slow,ticks):
    f,s=w; a=np.radians(yaw); d=np.array([f*np.cos(a)-s*np.sin(a),f*np.sin(a)+s*np.cos(a)]); n=np.hypot(*d); d=d/n if n else d; top=TOP*(WALK if slow else 1)*(1 if n else 0); x=x.copy(); v=v.copy()
    for _ in range(ticks):
        sp=np.hypot(*v)
        if sp>.1: v*=max(0,sp-max(sp,STOP)*FRICTION/64)/sp
        add=top-v@d
        if n and add>0: v+=d*min(add,ACCEL*max(top,TOP*WALK)/64)
        x+=v/64
    return x,v
class Runner:
    def __init__(s,path,end):
        s.B,s.end=path,end; s.left=0.; s.x=s.v=None
    def at(s,t): return np.array(s.B(min(t,s.end)))
    def jumps(s,t): return any(s.at(u+.12)[2]-s.at(u)[2]>24 or s.at(u)[2]-s.at(u+.12)[2]>34 for u in(t-.1,t,t+.1))
    def speed(s,t): return (s.at(t+.05)[:2]-s.at(t-.05)[:2])/.1
    def keys(s,t,dt,loose):
        """the keys to hold from now until the next picture"""
        q=s.at(t); s.left+=dt*64; n=int(s.left); s.left-=n; yaw=q[4]
        if not loose or s.x is None: s.x,s.v=q[:2].copy(),s.speed(t) if t<s.end else np.zeros(2)
        best=None; goal=s.at(t+.1)[:2]; vel=s.speed(t+.1) if t+.1<s.end else np.zeros(2)
        for w in WAYS:
            for slow in((False,True) if any(w) else (False,)):
                x,v=step(s.x,s.v,yaw,w,slow,6); e=np.hypot(*(x-goal))+.05*np.hypot(*(v-vel))+(.6 if (w,slow)!=getattr(s,'last',None) else 0)
                if best is None or e<best[0]: best=(e,w,slow)
        _,w,slow=best; s.last=(w,slow); s.x,s.v=step(s.x,s.v,yaw,w,slow,max(1,n)); f,d=w
        return ({'forward'} if f>0 else {'back'} if f<0 else set())|({'left'} if d>0 else {'right'} if d<0 else set())|({'sprint'} if slow else set())
