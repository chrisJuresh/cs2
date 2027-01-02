#!/bin/bash
# The Nuke outside molotov stopping a real T smoke, after first2.sh; then the queue goes on. log: check/first3.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST2 DONE" check/first2.log; do sleep 2; done
run block_nuke python -u code/blockfilm2.py block_nuke; cat $C/block_nuke.out | tail -5
echo FIRST3 DONE
