"""Wait until the PC has room for CS2 for a whole minute: graphics card under 45%, 12 GB of RAM free and 16 GB of commit left. `now` prints one reading instead."""
import ctypes,subprocess,sys,time
class M(ctypes.Structure): _fields_=[('n',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in('total','ram','ctotal','commit','vt','va','x')]
def look():
    m=M(); m.n=ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    r=subprocess.run(['nvidia-smi','--query-gpu=utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True).stdout.strip(); return int(r) if r.isdigit() else 100,m.ram/2**30,m.commit/2**30
if __name__=='__main__':
    n=0
    while True:
        g,r,c=look(); n=n+1 if g<45 and r>=12 and c>=16 else 0
        if n>=12 or 'now' in sys.argv: print(time.strftime('%X'),f'graphics {g}%, RAM free {r:.1f} GB, commit left {c:.1f} GB',flush=True); break
        time.sleep(5)
