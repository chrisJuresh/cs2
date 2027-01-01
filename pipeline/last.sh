#!/bin/bash
# The final pass: every pro's version of the throws that still never landed, with doors out of the way, then another take of each clip that still plays unevenly.
# Usage (from F:/cs2-data): bash code/last.sh <file that says EXTRAS DONE>      log: data/capture/last.log, ends with LAST DONE
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture; M="nuke overpass cache mirage dust2 inferno ancient train anubis vertigo"
until grep -q "EXTRAS DONE" "$1"; do sleep 3; done
has() { python -c "import json,sys; x=json.load(open('$C/$1.json')); x=x['all'] if 'all' in x else x; sys.exit(not any(i.startswith('$2-') for i in x))"; }
run() { o=$C/$1; t=$1; [ -f $o.done ] && return; shift; env TAG=$t "$@" > $o.out 2>&1; grep -q " recorded " $o.out && ! grep -q "connection lost" $o.out && touch $o.done || echo "$o failed"; echo "$(date +%X) $o: $(tail -1 $o.out)"; }
landed() { python - $1 $2 <<'P'
import json,sys
m,t=sys.argv[1:]; L=dict(s=60,m=60,f=100,h=100); G=json.load(open(f'data/capture/{m}_retry_gone1_log.json')); json.dump({e['id']:e['miss'] for e in G if 'aim' in e and e.get('miss',9999)<=L[e['id'].split('-')[2][0]]},open(f'data/capture/{t}.json','w'))
P
}
{ echo "$(date +%X) last pass starts"
python code/results.py | tail -1; python code/retake_lists.py
for m in $M; do has nodoor $m || continue
  run ${m}_retry_gone1 RETRY=1 DOORS=gone BAD=nodoor python code/capture.py $m 0 999; landed $m doorok1_$m
  has doorok1_$m $m && { run ${m}_retry_away1 RETRY=1 DOORS=away BAD=doorok1_$m python code/capture.py $m 0 999; run ${m}_retry_toward1 RETRY=1 DOORS=toward BAD=doorok1_$m NOLOAD=1 python code/capture.py $m 0 999; }
done
until grep -q "FOLLOWED" check/follow2.log; do sleep 3; done
python code/results.py | tail -1; python code/retake_lists.py
for m in $M; do has heldrough $m && run ${m}_retry_heldrough2 RESHOOT=heldrough python code/capture.py $m; done
echo "LAST DONE $(date +%X)"; } 2>&1 | tee $C/last.log &
sleep 5; until [ -f $C/last.log ]; do sleep 2; done; until grep -q "FOLLOWED" check/follow2.log; do sleep 5; done
END="LAST DONE" LOG=last bash code/follow3.sh site > check/follow3.log 2>&1
wait; echo "ALL RECORDED AND CUT $(date +%X)"
