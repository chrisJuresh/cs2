#!/bin/bash
# The hold-the-key spawn throws from the spawn itself (spawnfilm.py), then their where-to-stand and look-down pictures, after first5.sh. log: check/first8.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST5 DONE" check/first5.log; do sleep 2; done
ids() { python -c "
import json; print(','.join(sorted({p['id'] for p in json.load(open('next/spawn/plan.json')) if p['map']=='de_$1'}|{i for i in open('next/new_ids.txt').read().split() if i.startswith('$1-')})))" | tr -d '\r'; }
MAPS="cache train nuke dust2 ancient inferno"
for m in $MAPS; do run ${m}_retry_fromspawn PROPS=1 python -u code/spawnfilm.py $m; grep "alt\|spawn" $C/${m}_retry_fromspawn.out | cut -c1-150; done
for m in $MAPS; do python code/toasts.py ${m}_retry_fromspawn; done; python code/results.py | tail -1; mkdir -p check/before_stand2
for m in $MAPS; do cp $C/${m}_stand.json $C/${m}_touch.json check/before_stand2/; (cd render; node standcams.mjs $m && EXACT=1 node standcams.mjs $m && node touching.mjs $m) 2>&1 | tail -1; python code/addcams.py $m check/before_stand2 $(ids $m); done
for m in $MAPS; do i=$(ids $m)
  run stand_${m}_fromspawn IDS=$i TAG=stand_${m}_fromspawn python code/stands.py $m; [ -f $C/stand_${m}_fromspawn.done ] && IDS=$i TAG=stand_${m}_fromspawn python code/stands.py $m cut site
  run ground_${m}_fromspawn GROUND=1 IDS=$i TAG=ground_${m}_fromspawn python code/stands.py $m; [ -f $C/ground_${m}_fromspawn.done ] && GROUND=1 IDS=$i TAG=ground_${m}_fromspawn python code/stands.py $m cut site
done
echo FIRST8 DONE
