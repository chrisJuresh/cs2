#!/bin/sh
# sh run.sh <map>... : plan, cut, finish and review pictures for each map (soup and tracks must exist)
export NUMBA_NUM_THREADS=6; PY=F:/cs2-data/maquette/venv/Scripts/python.exe; cd "$(dirname "$0")"
for m in "$@"; do for v in sw se top; do cp -f F:/cs2-data/maquette/review/${m}_$v.png F:/cs2-data/maquette/review/prev_${m}_$v.png 2>/dev/null; done; $PY plan.py $m && $PY cut.py $m && $PY finish.py $m && node view.mjs $m F:/cs2-data/maquette/review/$m; done
