#!/bin/bash
# Open CS2 behind the player's windows, film the look-down pictures still missing and the unclear where-to-stand ones again. Usage (from F:/cs2-data): bash code/stills_all.sh
export PYTHONIOENCODING=utf8 PYTHONPATH=code; C=data/capture
tasklist | grep -qi cs2.exe || python code/behind.py launch || exit 1
rm -f $C/PAUSE
for m in ancient nuke cache anubis train overpass vertigo dust2 mirage inferno; do
  N=; if [ ! -f $C/ground_${m}_log.json ]; then GROUND=1 python code/stands.py $m > $C/ground_$m.out 2>&1; echo "$(date +%X) $(tail -1 $C/ground_$m.out)"; grep -h "no room\|lost\|Error" $C/ground_$m.out; N=1; fi
  [ -f $C/standredo2_${m}_log.json ] || NOLOAD=$N python code/standredo.py film $m
done
echo "STILLS DONE $(date +%X)"
