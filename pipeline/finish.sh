#!/bin/bash
# Everything still to record, in one queue that survives a crash of the game: it is reopened, and the recording it cut short is made again.
# Usage (from F:/cs2-data): bash code/finish.sh      log: data/capture/finish.log, ends with LAST DONE. Finished recordings have a .done file and are skipped, so it can be started again.
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture; M="nuke overpass cache mirage dust2 inferno ancient train anubis vertigo"
up() { tasklist //FI "IMAGENAME eq cs2.exe" | grep -qi cs2.exe; }
game() {          # open the game if it is gone, or if it has been open for two hours
  if up && [ $(( $(date +%s) - $(cat $C/opened_at 2>/dev/null || echo 0) )) -lt 7200 ]; then return; fi
  if up; then python -c "import cs2; cs2.attach()('quit')"; for i in $(seq 60); do up || break; sleep 1; done; sleep 8; fi
  for i in 1 2 3; do python code/behind.py launch | tail -1; up && break; sleep 15; done; date +%s > $C/opened_at; L=; echo "$(date +%X) game opened"; }
has() { python -c "import json,sys; x=json.load(open('$C/$1.json')); x=x['all'] if 'all' in x else x; sys.exit(not any(i.startswith('$2-') for i in x))"; }
run() { t=$1; o=$C/$1; [ -f $o.done ] && return; shift
  for k in 1 2; do game; env TAG=$t NOLOAD=$L "$@" > $o.out 2>&1
    if grep -q " recorded " $o.out && ! grep -q "connection lost\|^FAILED.*Connection" $o.out && up; then touch $o.done; break; fi
    echo "$(date +%X) $o failed, try $k"; L=; done; echo "$(date +%X) $o: $(tail -1 $o.out | cut -c1-150)"; L=1; }
landed() { python - $1 $2 $3 <<'P'
import json,sys
m,f,t=sys.argv[1:]; L=dict(s=60,m=60,f=100,h=100); G=json.load(open(f'data/capture/{f}_log.json')); json.dump({e['id']:e['miss'] for e in G if 'aim' in e and e.get('miss',9999)<=L[e['id'].split('-')[2][0]]},open(f'data/capture/{t}.json','w'))
P
}
doors() {          # map, list, round: gone first, then which way the door has to open for the ones that landed
  m=$1; run ${m}_retry_gone$3 RETRY=1 DOORS=gone BAD=$2 ${4:+TRIES=$4} python code/capture.py $m 0 999; [ -f $C/${m}_retry_gone$3.done ] || return; landed $m ${m}_retry_gone$3 doorok$3_$m
  has doorok$3_$m $m && { L=; run ${m}_retry_away$3 RETRY=1 DOORS=away BAD=doorok$3_$m ${4:+TRIES=$4} python code/capture.py $m 0 999; run ${m}_retry_toward$3 RETRY=1 DOORS=toward BAD=doorok$3_$m ${4:+TRIES=$4} python code/capture.py $m 0 999; }; }
{ echo "$(date +%X) starts"
for m in inferno ancient train anubis vertigo; do L=
  has shutmiss $m && run ${m}_retry_shut0 RETRY=1 DOORS=shut BAD=shutmiss python code/capture.py $m 0 999
  has heldrough $m && run ${m}_retry_heldrough RESHOOT=heldrough python code/capture.py $m
  has nodoor $m && doors $m nodoor 0 2
done
echo "RETAKES DONE $(date +%X)"
L=; run nuke_retry_towardf RETRY=1 DOORS=toward FAR=590,-1433,-400 BAD=far_nuke python code/capture.py nuke 0 999          # these four had their door opened from the wrong side
game; [ -f check/reticle_diff.png ] || { python code/reticle.py > check/reticle.out 2>&1; tail -1 check/reticle.out; }
for m in nuke mirage dust2 ancient inferno cache anubis; do L=; run pos_${m}_extra_retake EXTRA=1 python code/capture_pos.py $m; done
echo "EXTRAS DONE $(date +%X)"
python code/results.py | tail -1; python code/retake_lists.py
for m in $M; do L=; has nodoor $m && doors $m nodoor 1; done
echo "MISSES DONE $(date +%X)"
until grep -q "CAUGHT UP" check/follow3.log 2>/dev/null; do sleep 3; done
python code/results.py | tail -1; python code/retake_lists.py
for m in $M; do L=; has heldrough $m && run ${m}_retry_heldrough2 RESHOOT=heldrough python code/capture.py $m; done
echo "LAST DONE $(date +%X)"; } 2>&1 | tee $C/finish.log
