#!/bin/bash
# The whole count on every chosen match, in order. New places that pass the count but are in no list yet are printed by wide.py as TO REVIEW (pipeline/reviewed.json). Usage on the server: bash recount.sh   Progress: recount.log
cd /mnt/bay5/cs2-data; export PT=3 CPU=${CPU:-256} CPUS=${CPUS:-16}; M="ancient anubis cache dust2 inferno mirage nuke overpass train vertigo"; L=counts; mkdir -p $L site/data/wide site/data/buys site/data/links site/data/holds site/data/roles; say(){ echo "$(date +%T) $*"; }
run(){ MEM=$1 ./in.sh python code/$2 ${3:+$3} > $L/$4.txt 2>&1 || { say "FAILED $4"; tail -3 $L/$4.txt; }; }; export -f run say; export L
each(){ printf '%s\n' $M | xargs -P $1 -I{} bash -c "run $2 '$3' '$4 de_{}' ${3%.py}$5_{}"; say "$3 $4"; }
if [ "${1:-all}" = all ]; then rm -f site/data/contact*/*; run 9g all_tables.py "" all_tables; tail -2 $L/all_tables.txt; each 2 8g contact_prep.py ""; each 2 8g contact_prep.py --rest _rest; SMEM=12g bash sight.sh 7 > $L/sight.txt 2>&1; say sight; fi
run 6g seen.py "" seen; run 9g contacts.py "" contacts; each 3 6g wide.py ""; run 4g wide.py --join join; each 3 6g played.py ""; run 8g buys.py "" buys; run 6g together.py "" together; run 6g together.py --buys together_buys; each 3 6g links.py ""; each 2 8g holds.py ""; bash roles.sh > $L/roles.txt 2>&1
grep -lE "Error|Traceback" $L/*.txt; say "counted"
