#!/bin/bash
# which player holds which spots, five maps at once, then the colours. Usage on the server: bash roles.sh [maps]
cd /mnt/bay5/cs2-data; export PT=1 CPU=256 CPUS=16
printf "%s\n" ${*:-mirage dust2 inferno ancient nuke overpass vertigo train anubis cache} | xargs -P 5 -I{} bash -c "MEM=4g ./in.sh python code/roles.py de_{} > counts/roles_{}.txt 2>&1 || echo FAILED {}"; MEM=3g ./in.sh python code/roles.py --colours; echo "$(date +%T) roles"
