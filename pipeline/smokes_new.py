"""Usual smokes and fires for the spots that still need filming, on every match: runs the position half of always.py, and smoke_examples.py, with the files of those spots.
Usage (where data/contact holds every round; paths_new.py first): python code/smokes_new.py look <map>...;  node seenall.mjs <map> in render;  python code/always_pick.py;  python code/smokes_new.py examples <out.json>
data/capture/paths.json there has to be the paths_new.py file, and data/capture/pos_pick.json an empty {}"""
import os,sys; sys.path.insert(0,'code')
def source(f):
    s=open(f'code/{f}.py',encoding='utf8').read(); a="C='data/clean/'"; assert s.count(a)==1; s=s.replace(a,"C='data/all/'")      # all matches, not only the first set
    a="glob.glob(f'data/contact/{m}_contacts*.json')"; assert s.count(a)==1; return s.replace(a,"glob.glob(f'data/contact*/{m}_contacts*.json')")      # and the rounds that are not full buys
if sys.argv[1]=='look':
    s=source('always'); i=s.index("    T=pl.read_parquet(f'data/throws_by_map/"); j=s.index("    os.makedirs('data/always',exist_ok=True)"); s=s[:i]+"    few=[]\n"+s[j:s.index("if __name__=='__main__':")]; g={'__name__':'look'}; exec(compile(s,'always','exec'),g)
    for m in sys.argv[2:]: g['main'](m)
else:
    s=source('smoke_examples'); assert s.count("open('data/capture/paths_smoke.json','w')")==1; exec(compile(s.replace("open('data/capture/paths_smoke.json','w')","open(sys.argv[2],'w')"),'examples','exec'),{'__name__':'x'})
