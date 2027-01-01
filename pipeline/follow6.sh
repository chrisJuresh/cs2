#!/bin/bash
# While smokes.sh records, cut each finished recording gently. Usage (from F:/cs2-data): bash code/follow6.sh <site>     log: check/follow6.log, ends with FOLLOWED
export PYTHONIOENCODING=utf8 PYTHONPATH=code W=1; C=data/capture; touch check/followed6.txt
one() { t=$1; m=$(echo $t | sed -E 's/^(pos|hold|stand)_//;s/_.*//')
  case $t in
    hold_*) TAG=$t python code/holdshots.py $m cut $2 | tail -1;;
    stand_*) TAG=$t python code/stands.py $m cut $2 | tail -1;;
    pos_*) python code/toasts.py $t | tail -1; python code/cut_pos.py $m $2 $t | tail -1;;
    *) python code/toasts.py $t | tail -1; python code/results.py > check/results.out 2>&1 || tail -2 check/results.out; python code/recut.py $2 1 2>&1 | grep "FAILED\|RECUT DONE\|Error"
      python -c "
import json; B=json.load(open('data/capture/results.json')); print('\n'.join(i for i in B if B[i]['tag']=='$t'))" > check/follow_$t.txt; python code/even.py $2 check/follow_$t.txt 1 > check/even_$t.txt; echo "even: $(tail -1 check/even_$t.txt)";;
  esac; }
while :; do end=$(grep -c "ALL DONE" $C/smokes3.log)
  for t in $(ls -tr $C/nuke_retry_p{shut,open,away,toward}.done $C/*_retry_smooth.done 2>/dev/null | sed 's#.*/##;s#\.done##'); do grep -qx $t check/followed6.txt && continue; echo "$(date +%X) $t"; one $t $1 2>&1; echo $t >> check/followed6.txt; done
  [ $end -gt 0 ] && break; sleep 10
done; echo "FOLLOWED $(date +%X)"
