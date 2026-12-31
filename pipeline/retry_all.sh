#!/bin/bash
# Second pass: lineups that missed, in batches of 60, then the position shots that were spoiled. Usage (from F:/cs2-data): python code/results.py; cp data/capture/misses.json data/capture/misses1.json; bash code/retry_all.sh mirage dust2 ...
# misses1.json is a frozen copy, because results.py rewrites misses.json as recordings come in.
export PYTHONIOENCODING=utf8 SAY=1
for m in "$@"; do
  n=$(python -c "import json;print(sum(i.startswith('$m-') for i in json.load(open('data/capture/misses1.json'))))"); unset NOLOAD
  for ((a=0;a<n;a+=60)); do o=data/capture/${m}_retry$a; [ -f $o.done ] && continue
    RETRY=1 python code/capture.py $m $a 60 > $o.out 2>&1; grep -q " recorded " $o.out && touch $o.done || { echo "$m retry $a failed"; tail -2 $o.out; }; export NOLOAD=1; echo "$m retry $a: $(tail -1 $o.out)"; done
  r=data/capture/pos_${m}_redo.json; o=data/capture/pos_${m}_retake
  if [ -f $r ] && [ "$(cat $r)" != "[]" ] && [ ! -f $o.done ]; then REDO=1 python code/capture_pos.py $m > $o.out 2>&1; grep -q "positions recorded" $o.out && touch $o.done || echo "$m position retake failed"; echo "$m: $(tail -1 $o.out)"; fi
done
echo RETRY DONE
