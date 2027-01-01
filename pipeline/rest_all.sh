#!/bin/bash
# Every clip still to be recorded, one map load each: the four held lists as one (heldrest.json), and the open-door retry for the two maps it had not reached. Skips what is done. Usage (from F:/cs2-data): bash code/rest_all.sh <map>...
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
run() { o=$C/$1; [ -f $o.done ] && return; shift; env "$@" > $o.out 2>&1; grep -q " recorded " $o.out && ! grep -q "connection lost" $o.out && touch $o.done || echo "$o failed"; echo "$(date +%X) $o: $(tail -1 $o.out)"; }
for m in "$@"; do
  run ${m}_retry_heldrest RESHOOT=heldrest python code/capture.py $m
  [ -f $C/${m}_retry_heldrest.done ] && touch $C/${m}_retry_held{1,2,3,4}.done
  case $m in inferno|vertigo) run ${m}_retry_open0 OPEN=1 RETRY=1 NOLOAD=1 python code/capture.py $m 0 999;; esac
done
echo "CLIPS DONE $(date +%X): $*"
