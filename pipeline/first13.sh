#!/bin/bash
# Where-to-stand and look-down pictures for the last three spawn throws, after first12.sh. log: check/first13.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST12 DONE" check/first12.log; do sleep 2; done
for t in cache_retry_fromspawn1 train_retry_fromspawn1 dust2_retry_late7_fire dust2_retry_late4_fire dust2_retry_late2_fire mirage_retry_exactfirst cache_retry_first nuke_retry_doorcheck overpass_retry_doorcheck inferno_retry_doorcheck train_retry_doorcheck; do [ -f $C/${t}_log.json ] && python code/toasts.py $t | tail -1; done; python code/results.py | tail -1; mkdir -p check/before_stand3
for p in cache:cache-t-s258 train:train-ct-s011,train-ct-s019; do m=${p%%:*}; i=${p#*:}
  cp $C/${m}_stand.json $C/${m}_touch.json check/before_stand3/; (cd render; node standcams.mjs $m && EXACT=1 node standcams.mjs $m && node touching.mjs $m) 2>&1 | tail -1; python code/addcams.py $m check/before_stand3 $i
  run stand_${m}_fromspawn1 IDS=$i TAG=stand_${m}_fromspawn1 python code/stands.py $m; [ -f $C/stand_${m}_fromspawn1.done ] && IDS=$i TAG=stand_${m}_fromspawn1 python code/stands.py $m cut site
  run ground_${m}_fromspawn1 GROUND=1 IDS=$i TAG=ground_${m}_fromspawn1 python code/stands.py $m; [ -f $C/ground_${m}_fromspawn1.done ] && GROUND=1 IDS=$i TAG=ground_${m}_fromspawn1 python code/stands.py $m cut site
done
echo FIRST13 DONE
