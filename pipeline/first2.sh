#!/bin/bash
# The spawn versions and the two new smoke-stopping molotovs (next/new_ids.txt): practise, film, and picture where to stand. Runs after first.sh. log: check/first2.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST DONE" check/first.log; do sleep 2; done
for m in cache nuke dust2 train; do ids=$(grep "^$m-" next/new_ids.txt | paste -sd, | tr -d '\r')
  run practise_${m}_spawn RAW=raw_spawn FORCE=1 ONLY=3 bash -c "python -u code/exact.py $m $ids && echo recorded the practice"; grep "==" $C/practise_${m}_spawn.out | cut -c1-170
  run ${m}_retry_spawn PROPS=1 TAG=${m}_retry_spawn python -u code/exactfilm.py $m $ids; tail -$(echo $ids | tr ',' '\n' | wc -l) $C/${m}_retry_spawn.out | cut -c1-130
done
for m in cache nuke dust2 train; do ids=$(grep "^$m-" next/new_ids.txt | paste -sd, | tr -d '\r')
  run stand_${m}_spawn IDS=$ids TAG=stand_${m}_spawn python code/stands.py $m; [ -f $C/stand_${m}_spawn.done ] && IDS=$ids TAG=stand_${m}_spawn python code/stands.py $m cut site
  run ground_${m}_spawn GROUND=1 IDS=$ids TAG=ground_${m}_spawn python code/stands.py $m; [ -f $C/ground_${m}_spawn.done ] && GROUND=1 IDS=$ids TAG=ground_${m}_spawn python code/stands.py $m cut site
done
echo FIRST2 DONE
