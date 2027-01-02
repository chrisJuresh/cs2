"""The lineup half of always.py for lineups that are not on the site yet, on every match. data/site3.json, data/capture and data/always have to be the new lineups' own (server/addviews.sh mounts them).
Usage: python code/smokes_add.py <map>...   then node seenall.mjs <map> in render, and python code/always_pick.py"""
import sys; sys.path.insert(0,'code')
s=open('code/always.py',encoding='utf8').read(); s=s[:s.index("if __name__=='__main__':")]
for a,b in(("C='data/clean/'","C='data/all/'"),("data/throws_by_map/","data/throws_by_map_all/")): assert s.count(a)==1,a; s=s.replace(a,b)
a=s.index("    R=[]; [R.extend("); b=s.index("    T=pl.read_parquet(f'data/throws_by_map_all/"); g={'__name__':'add'}; exec(compile(s[:a]+s[b:],'always','exec'),g)
for m in sys.argv[1:]: g['main'](m)
