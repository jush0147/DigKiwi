#!/usr/bin/env bash
# Real game audit of V2 Wide in sixteen parts of 100 boards. Finished parts are kept.
# audit.sh BINARY NET
set -euo pipefail
cd "$(dirname "$0")/results"
mkdir -p wide
for s in $(seq 23 38); do
  test -s wide/$s.csv && continue
  "$1" "$2" 25 64 10 5 32 $s wide > wide/$s.part 2> wide/$s.err
  mv wide/$s.err wide/$s.txt
  mv wide/$s.part wide/$s.csv
done
