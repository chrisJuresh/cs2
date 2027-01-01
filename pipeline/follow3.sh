#!/bin/bash
# While the game records, cut each finished map's clips gently and measure how evenly they play. Usage (from F:/cs2-data): bash code/follow.sh <site>     stops by itself once everything is recorded and cut
export PYTHONIOENCODING=utf8 PYTHONPATH=code; C=data/capture
one() { [ -f $C/$1_toasts.json ] || python code/toasts.py $1 | tail -1
  python code/results.py > check/results.out 2>&1 || { tail -2 check/results.out; return; }
  python code/recut.py $2 1 2>&1 | grep "FAILED\|RECUT DONE\|Error"
  python - $1 > check/follow_$1.txt <<'P'
import json,sys
B=json.load(open('data/capture/results.json')); print('\n'.join(i for i in B if B[i]['tag']==sys.argv[1]))
P
  python code/even.py $2 check/follow_$1.txt 1 > check/even_$1.txt; echo "$(date +%X) $1: $(tail -1 check/even_$1.txt)"; }
while :; do
  miss=$(grep -c 'MISSES DONE' $C/finish.log)
  end=$(grep -c "${END:-CLIPS DONE}" $C/${LOG:-rest}.log)
  for t in $(ls $C/*_retry_heldrest.done $C/*_retry_open0.done $C/*_retry_heldrest_gap?.done $C/*_retry_heldrough.done $C/*_retry_{shut,gone,away,toward}0.done $C/*_retry_{gone,away,toward}1.done $C/*_retry_towardf.done $C/*_retry_heldrough2.done 2>/dev/null | sed 's#.*/##;s#\.done##'); do grep -qx $t check/followed.txt 2>/dev/null && continue; one $t $1; echo $t >> check/followed.txt; done
  [ $miss -gt 0 ] && echo 'CAUGHT UP'          # every recording made so far is cut and measured: the uneven ones can be listed
  [ $end -gt 0 ] && break; sleep 20
done
echo "FOLLOWED $(date +%X)"
