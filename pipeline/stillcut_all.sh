#!/bin/bash
# Cut every still again whose film was matched one place out, and lay them out, gently. Usage (from F:/cs2-data): bash code/stillcut_all.sh <site>
export PYTHONIOENCODING=utf8 PYTHONPATH=code W=${W:-1}
for m in dust2 mirage inferno ancient nuke cache anubis train overpass vertigo; do
  python code/stands.py $m cut $1; python code/sheet.py $1 $m stand; GROUND=1 python code/stands.py $m cut $1; python code/sheet.py $1 $m ground
done
echo "STILLS CUT"
