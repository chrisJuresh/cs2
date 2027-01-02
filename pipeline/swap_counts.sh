#!/bin/bash
# Put the recount in next/data in place of the one in data/. The old files are kept in data/old_counts. Run from F:/cs2-data when nothing is filming positions or dots: bash code/swap_counts.sh
set -e; cd "$(dirname "$0")/.."; [ -d data/old_counts ] && { echo "already swapped"; exit 1; }
L="names2 holdnames holds holdviews links roles wide buys buys.json positions2.json together.json together_buys.json assign2.parquet assign_buys.parquet"
for x in $L all; do [ -e next/data/$x ] || { echo "missing next/data/$x"; exit 1; }; done
mkdir data/old_counts; for x in $L; do [ -e data/$x ] && mv data/$x data/old_counts/; cp -r next/data/$x data/; done; cp -r next/data/all data/all; cp -r next/data/newlineups data/; echo swapped
