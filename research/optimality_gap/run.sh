#!/usr/bin/env bash
# Solve three small games and measure every searcher. About 5 GB and an hour on four cores.
set -euo pipefail
cd "$(dirname "$0")"
bin=${1:?path to optimality-gap}
for set in iIVO IVTO VOJL; do
  [ -s results/$set.csv ] || { "$bin" $set 3 3 16000 > results/$set.part && mv results/$set.part results/$set.csv; }
done
