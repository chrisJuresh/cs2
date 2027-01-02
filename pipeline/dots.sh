#!/bin/bash
# Pictures for the new dots. Takes over the last part of newspots.sh: the position clips (pos-*) are now filmed by another chat, which goes first and writes PEEKS DONE to check/peeks.log. Adds to check/newspots.log, ends with DOTS DONE
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture; MAPS="mirage dust2 inferno nuke ancient anubis cache overpass train vertigo"
until grep -q "FIRST16 DONE" check/first16.log 2>/dev/null && grep -q "PEEKS DONE" check/peeks.log 2>/dev/null; do sleep 10; done
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
for f in full rest; do for m in $MAPS; do
  ids=$(python -c "
import json
T=json.load(open('next/to_film.json'))['dots']; D=json.load(open('data/holdviews/de_$m.json')); print(','.join(x['id'] for x in T if x['map']=='$m' and x['id'] in D and (x['buy']=='full')==('$f'=='full')))" | tr -d '\r')
  [ -z "$ids" ] && continue; t=hold_${m}_new_$f; run $t IDS=$ids TAG=$t python code/holdshots.py $m; [ -f $C/$t.done ] && TAG=$t python code/holdshots.py $m cut site | tail -1
done; done; echo DOTS DONE
