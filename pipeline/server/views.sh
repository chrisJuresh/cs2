#!/bin/bash
# What is looked at from every dot, after recount.sh: python reads, node checks the walls. Usage on the server: bash views.sh [maps]
cd /mnt/bay5/cs2-data; export PT=3 CPU=256 CPUS=16; M="${*:-ancient anubis cache dust2 inferno mirage nuke overpass train vertigo}"; mkdir -p counts site/data/holdviews
nd(){ docker run --rm --network none --user 1001:1001 --memory 6g --cpu-shares 256 -v $PWD/site:/site -w /site/render -e ROOT=/site/ node:22-slim node "$@"; }; export -f nd
one(){ { MEM=9g ./in.sh env STAGE=rays python code/holdviews.py de_$1 && nd reach.mjs $1 && MEM=9g ./in.sh env STAGE=views python code/holdviews.py de_$1 && nd smokesight.mjs $1 && MEM=2g ./in.sh python code/holdsmokes.py de_$1; } > counts/views_$1.txt 2>&1 || echo "FAILED $1"; }; export -f one
printf '%s\n' $M | xargs -P 2 -I{} bash -c 'one {}'; echo "$(date +%T) views"
