#!/bin/bash
# After the lineups: clips from every new position spot, then the new dots. Spots that usually have a smoke or fire up wait for real rounds that had it (next/paths_smoke_new.json). log: check/newspots.log, ends with SPOTS DONE and then DOTS DONE
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture; MAPS="mirage dust2 inferno nuke ancient anubis cache overpass train vertigo"
until [ -f $C/stand_exact.done ]; do sleep 5; done
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
cutpos() { t=$1; [ -f $C/$t.cut ] && return; nice python code/toasts.py $t | tail -1; nice python code/cut_pos.py $m site $t | tail -1 && touch $C/$t.cut; }
pick() { python - $1 $m <<'P' | tr -d '\r'
import json,os,sys
how,m=sys.argv[1:]; T=[x for x in json.load(open('next/to_film.json'))['spots'] if x['map']==m]; f='next/paths_smoke_new.json'; W={k.split('@')[0] for k in json.load(open(f))} if os.path.exists(f) else set(); A=json.load(open('data/capture/paths.json'))
if how=='first': print(','.join(x['id']+'@0' for x in sorted(T,key=lambda x:not x['full']) if f"{m}|{x['id']}" not in W))
elif how=='smoke': print(','.join(x['id'][4:].replace('-',':') for x in T if f"{m}|{x['id']}" in W))
else:
    f=f'data/capture/pos_{m}_takes_retake_new_redo.json'; R=json.load(open(f)) if os.path.exists(f) else []; print(','.join(f"{i.split('@')[0]}@{k}" for i,why in R for k in((0,1,2) if why=='pop-up' else (1,2,3,4,5)) if f"{m}|{i.split('@')[0]}"+(f'@{k}' if k else '') in A))
P
}
merge() { if [ -f next/paths_smoke_new.json ]; then python - <<'P'
import json
a=json.load(open('data/capture/paths_smoke.json')); a.update(json.load(open('next/paths_smoke_new.json'))); json.dump(a,open('data/capture/paths_smoke.json','w'))
P
  for m in $MAPS; do (cd render; nice node poscams.mjs $m smoke 2>&1 | tail -1); done; fi
}
merge
for m in $MAPS; do i=$(pick first); [ -n "$i" ] && { t=pos_${m}_takes_retake_new; run $t TAKES=$i SUFFIX=_new python code/capture_pos.py $m; [ -f $C/$t.done ] && { cutpos $t & }; }; done; wait
for m in $MAPS; do i=$(pick again); [ -n "$i" ] && { t=pos_${m}_takes_retake_new2; run $t TAKES=$i SUFFIX=_new2 python code/capture_pos.py $m; [ -f $C/$t.done ] && { cutpos $t & }; }; done; wait
merge
for m in $MAPS; do i=$(pick smoke); [ -n "$i" ] && { t=pos_${m}_smoke_retake_new; run $t PROPS=1 SUFFIX=_new python code/capture_pos.py $m $i; [ -f $C/$t.done ] && { cutpos $t & }; }; done; wait
echo SPOTS DONE
# every older position clip again: the early way could stutter, and the enemy slid along without moving their legs
for m in $MAPS; do i=$(python code/lagjobs.py $m plain 2>/dev/null | tr -d '\r'); [ -n "$i" ] && { t=pos_${m}_takes_retake_smooth; run $t TAKES=$i SUFFIX=_smooth python code/capture_pos.py $m; [ -f $C/$t.done ] && { cutpos $t & }; }
  i=$(python code/lagjobs.py $m smoke 2>/dev/null | tr -d '\r'); [ -n "$i" ] && { t=pos_${m}_smoke_retake_smooth; run $t PROPS=1 SUFFIX=_smooth python code/capture_pos.py $m $i; [ -f $C/$t.done ] && { cutpos $t & }; }; done; wait
echo SMOOTH DONE
for f in full rest; do for m in $MAPS; do
  ids=$(python -c "
import json
T=json.load(open('next/to_film.json'))['dots']; D=json.load(open('data/holdviews/de_$m.json')); print(','.join(x['id'] for x in T if x['map']=='$m' and x['id'] in D and (x['buy']=='full')==('$f'=='full')))" | tr -d '\r')
  [ -z "$ids" ] && continue; t=hold_${m}_new_$f; run $t IDS=$ids TAG=$t python code/holdshots.py $m; [ -f $C/$t.done ] && TAG=$t python code/holdshots.py $m cut site | tail -1
done; done; echo DOTS DONE
