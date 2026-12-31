#!/bin/bash
# Record every lineup of the given maps in chunks, so one crash costs one chunk. Finished chunks are skipped on a rerun.
# Usage (from F:/cs2-data): bash code/record_all.sh mirage dust2 ...
export PYTHONIOENCODING=utf8 SAY=1; N=100
for m in "$@"; do
  total=$(python -c "import json;print(len(json.load(open('data/site3.json'))['de_$m']['lineups']))"); unset NOLOAD
  for ((a=0;a<total;a+=N)); do
    o=data/capture/${m}_$a; [ -f $o.done ] && continue
    for try in 1 2; do
      python code/capture.py $m $a $N > $o.out 2>&1
      if grep -q " recorded " $o.out && ! grep -q "connection lost" $o.out; then touch $o.done; break; fi
      echo "$m $a failed: $(tail -1 $o.out)"; taskkill //IM ffmpeg.exe //F >/dev/null 2>&1; unset NOLOAD
      tasklist | grep -qi cs2.exe || python -c "import sys;sys.path.insert(0,'code');import cs2;cs2.launch()"
      sleep 15
    done
    export NOLOAD=1; echo "$m $a: $(python code/tally.py ${m}_$a $m | head -2 | tr '\n' ' ')"
  done
  o=data/capture/pos_$m
  if [ ! -f $o.done ]; then for try in 1 2; do python code/capture_pos.py $m > $o.out 2>&1; grep -q "positions recorded" $o.out && { touch $o.done; break; }; taskkill //IM ffmpeg.exe //F >/dev/null 2>&1; sleep 10; done; echo "$m: $(tail -1 $o.out)"; fi
done
echo ALL DONE
