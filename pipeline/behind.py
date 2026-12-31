"""Put the CS2 window behind everything else without minimising it, and give the keyboard back to the window that had it. Usage: python code/behind.py [launch]"""
import sys; sys.path.insert(0,'code')
import ctypes, time, cs2
from ctypes import wintypes as w
U=ctypes.windll.user32; U.GetForegroundWindow.restype=w.HWND; U.FindWindowW.restype=w.HWND
U.SetWindowPos.argtypes=[w.HWND,w.HWND]+[ctypes.c_int]*4+[ctypes.c_uint]; U.SetForegroundWindow.argtypes=[w.HWND]; U.IsIconic.argtypes=[w.HWND]
def game(): return U.FindWindowW('SDL_app','Counter-Strike 2')
def behind(back=None):
    g=game()
    if not g: return print('no CS2 window')
    if U.IsIconic(g): U.ShowWindow(w.HWND(g),4)          # shown, but not made active
    U.SetWindowPos(g,1,0,0,0,0,0x1|0x2|0x10)             # bottom of the pile; keep size, place and focus
    if back and U.GetForegroundWindow()==g: U.SetForegroundWindow(back)
    print('behind; in front now is CS2:',U.GetForegroundWindow()==g,'minimised:',bool(U.IsIconic(g)))
if __name__=='__main__':
    was=U.GetForegroundWindow()
    if 'launch' in sys.argv:
        cs2.launch(); print('connected',flush=True); time.sleep(20)
        import subprocess; subprocess.run(['powershell','-NoProfile','-Command',"(Get-Process cs2).PriorityClass='AboveNormal'"])          # fewer hitches while the player uses the PC
    behind(was)
