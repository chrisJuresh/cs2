#!/bin/bash
# Film the dots, the spots from wide.py, and everything that usually has a smoke or fire in view, map by map. Survives a crash of the game. Usage (from F:/cs2-data): bash code/smokes.sh      log: data/capture/smokes.log, ends with SMOKES DONE
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
up() { tasklist //FI "IMAGENAME eq cs2.exe" | grep -qi cs2.exe; }
game() { if up && [ $(( $(date +%s) - $(cat $C/opened_at 2>/dev/null || echo 0) )) -lt 7200 ]; then return; fi
  if up; then python -c "import cs2; cs2.attach()('quit')"; for i in $(seq 60); do up || break; sleep 1; done; sleep 8; fi
  for i in 1 2 3; do python code/behind.py launch | tail -1; up && break; sleep 15; done; date +%s > $C/opened_at; echo "$(date +%X) game opened"; }
run() { t=$1; o=$C/$1; [ -f $o.done ] && return; shift
  for k in 1 2; do while [ -d $C/HOLD ]; do sleep 2; done; game; env "$@" > $o.out 2>&1 < /dev/null
    if grep -q "recorded\|nothing new" $o.out && ! grep -q "connection lost\|^FAILED.*Connection\|Traceback" $o.out && up; then touch $o.done; break; fi; echo "$(date +%X) $t failed, try $k: $(tail -1 $o.out | cut -c1-150)"; done; echo "$(date +%X) $t: $(tail -1 $o.out | cut -c1-150)"; }
{ echo "$(date +%X) starts"
for m in ${MAPS:-mirage dust2 inferno nuke ancient anubis cache overpass train vertigo}; do
  ids=$(tr -d '\r' < $C/wide_ids.txt | grep "^$m " | cut -d' ' -f2)
  [ -f $C/pos_${m}_extra_retake_wide_log.json ] && grep -q recorded $C/pos_${m}_extra_retake_wide.out && touch $C/pos_${m}_extra_retake_wide.done
  run pos_${m}_extra_retake_wide EXTRA=1 SUFFIX=_wide python code/capture_pos.py $m $ids
  run hold_$m python code/holdshots.py $m
  grep -q '"pos-' data/always/$m.json && run pos_${m}_smoke_retake PROPS=1 python code/capture_pos.py $m
  run ${m}_retry_props RESHOOT=props PROPS=1 python code/capture.py $m
  run stand_${m}_props PROPS=1 TAG=stand_${m}_props python code/stands.py $m
done; echo "SMOKES DONE $(date +%X)"; } 2>&1 | tee -a $C/smokes.log
