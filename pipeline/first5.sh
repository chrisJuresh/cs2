#!/bin/bash
# nuke-t-m232 filmed faster than practised, so try shorter runs, after first4.sh. log: check/first5.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST4 DONE" check/first4.log; do sleep 2; done
run nuke_retry_tuned PROPS=1 TUNE=.1,.085,.07,.055,.04,.025,.01,.115,.06,.03 TAG=nuke_retry_tuned python -u code/exactfilm.py nuke nuke-t-m232; grep m232 $C/nuke_retry_tuned.out
echo FIRST5 DONE
