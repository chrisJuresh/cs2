#!/bin/sh
# sh run.sh <map>... : plan, cut, paint the walls, finish and review pictures for each map (soup and tracks must exist)
export NUMBA_NUM_THREADS=${NUMBA_NUM_THREADS:-6}; R=${MAQUETTE_REVIEW:-F:/cs2-data/maquette/review}; PY=F:/cs2-data/maquette/venv/Scripts/python.exe; cd "$(dirname "$0")"
for m in "$@"; do for v in sw se top; do cp -f $R/${m}_$v.png $R/prev_${m}_$v.png 2>/dev/null; done; $PY plan.py $m && $PY cut.py $m && $PY facing.py $m && $PY finish.py $m && node view.mjs $m $R/$m; done
