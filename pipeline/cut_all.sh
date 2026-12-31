#!/bin/bash
# Cut each map as soon as it is recorded, at low priority beside the recording. Usage (from F:/cs2-data): bash code/cut_all.sh <site folder> mirage dust2 ...
export PYTHONIOENCODING=utf8; out=$1; shift
for m in "$@"; do
  until [ -f data/capture/pos_$m.done ]; do sleep 10; done
  python code/results.py > data/capture/results.out
  for f in data/capture/${m}_[0-9]*.done; do t=$(basename $f .done); [ -f data/capture/cut_$t.done ] && continue; nice -n 15 python code/cut.py $t $m $out 2 > data/capture/cut_$t.out 2>&1 && touch data/capture/cut_$t.done; echo "$t: $(tail -1 data/capture/cut_$t.out)"; done
  [ -f data/capture/cut_pos_$m.done ] || { nice -n 15 python code/cut_pos.py $m $out > data/capture/cut_pos_$m.out 2>&1 && touch data/capture/cut_pos_$m.done; echo "$(tail -1 data/capture/cut_pos_$m.out)"; }
done
echo CUT DONE
