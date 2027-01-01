#!/bin/bash
# After the queue: film again whatever short.py says was cut off. Usage (from F:/cs2-data): bash code/fix.sh
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
until grep -q "LAST DONE" $C/finish.log; do sleep 3; done
for k in 1 2 3; do python code/short.py | tee check/short.txt; grep -q "film .* s, throws" check/short.txt || break
  grep "film .* s, throws" check/short.txt | cut -d: -f1 | while read t; do m=${t%%_*}; echo "$(date +%X) again: $t"; rm -f $C/$t.done $C/${t}_t0.json $C/${t}_toasts.json
    tasklist | grep -qi cs2.exe || python code/behind.py launch | tail -1
    case $t in
      *_heldrough2) TAG=$t RESHOOT=heldrough python code/capture.py $m ;;
      *_gone1|*_away1|*_toward1) d=${t##*_}; d=${d%1}; b=doorok1_$m; [ $d = gone ] && b=nodoor; TAG=$t RETRY=1 DOORS=$d BAD=$b python code/capture.py $m 0 999 ;;
      *) echo "do $t by hand" ;;
    esac < /dev/null > $C/$t.out 2>&1; tail -1 $C/$t.out; done; done
echo "FIX DONE $(date +%X)"
