#!/bin/bash
# After retry_all.sh: scan the retakes for pop-ups, choose the best take of every lineup, cut the ones that improved, and rebuild the data. Usage (from F:/cs2-data): bash code/cut_retry.sh <site folder>
export PYTHONIOENCODING=utf8; out=$1
until grep -q "RETRY DONE" data/capture/retry.log; do sleep 10; done
for f in data/capture/*_retry*.done data/capture/pos_*_retake.done; do nice -n 10 python code/toasts.py $(basename $f .done) >> data/capture/toasts_retry.out 2>&1 || echo "scan failed: $f"; done
python code/results.py $out/spots.js
for f in data/capture/*_retry*.done; do t=$(basename $f .done); [ -f data/capture/cut_$t.done ] && continue; nice -n 10 python code/cut.py $t ${t%%_*} $out 3 > data/capture/cut_$t.out 2>&1 && touch data/capture/cut_$t.done || echo "cut failed: $t"; echo "$t: $(tail -1 data/capture/cut_$t.out)"; done
for f in data/capture/pos_*_retake.done; do m=$(basename $f _retake.done); m=${m#pos_}; nice -n 10 python code/cut_pos.py $m $out pos_${m}_retake > data/capture/cut_pos_${m}_retake.out 2>&1 || echo "cut failed: $m positions"; tail -1 data/capture/cut_pos_${m}_retake.out; done
python code/publish.py $out
echo CUT RETRY DONE
