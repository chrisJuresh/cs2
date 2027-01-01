#!/bin/bash
# After the stills: rough clips again, misses with other pros' versions, and the never-landed with doors out of the way. One map load per state that needs fresh doors. Usage (from F:/cs2-data): bash code/retakes.sh <map>...
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
has() { python -c "import json,sys; x=json.load(open('$C/$1.json')); x=x['all'] if 'all' in x else x; sys.exit(not any(i.startswith('$2-') for i in x))"; }
run() { o=$C/$1; [ -f $o.done ] && return; shift; env "$@" > $o.out 2>&1; grep -q " recorded " $o.out && ! grep -q "connection lost" $o.out && touch $o.done || echo "$o failed"; echo "$(date +%X) $o: $(tail -1 $o.out)"; L=1; }
for m in "$@"; do L=
  has shutmiss $m && run ${m}_retry_shut0 RETRY=1 DOORS=shut BAD=shutmiss python code/capture.py $m 0 999          # first, while nothing is open or broken
  has heldrough $m && run ${m}_retry_heldrough RESHOOT=heldrough NOLOAD=$L python code/capture.py $m
  if has nodoor $m; then run ${m}_retry_gone0 RETRY=1 DOORS=gone BAD=nodoor TRIES=2 NOLOAD=$L python code/capture.py $m 0 999
    python - $m <<'P'
import json,sys
m=sys.argv[1]; L=dict(s=60,m=60,f=100,h=100); G=json.load(open(f'data/capture/{m}_retry_gone0_log.json')); json.dump({e['id']:e['miss'] for e in G if 'aim' in e and e.get('miss',9999)<=L[e['id'].split('-')[2][0]]},open('data/capture/doorok.json','w'))
P
    if has doorok $m; then cp $C/doorok.json $C/doorok_$m.json; run ${m}_retry_away0 RETRY=1 DOORS=away BAD=doorok_$m TRIES=2 python code/capture.py $m 0 999; run ${m}_retry_toward0 RETRY=1 DOORS=toward BAD=doorok_$m TRIES=2 NOLOAD=1 python code/capture.py $m 0 999; fi
  fi
done
echo "RETAKES DONE $(date +%X)"
