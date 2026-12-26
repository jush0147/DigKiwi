#!/bin/bash
# Optional exploratory screen only, separate from the proofs.
set -euo pipefail
mkdir -p target
python3 shapes.py >target/minos.h
g++ -std=c++17 -O3 -march=native scan.cpp -o target/scan
python3 cases.py >target/seed
for i in 0 8 1 7 6 5 4 2 3;do
grep "^$i" target/seed >target/case
split -n r/4 -d target/case target/block
printf '%s\n' target/block?? |xargs -P4 -I{} bash -c 'target/scan <"$1" >"$1".data 2>"$1".stat' _ {}
cat target/block??.data |awk '$3>=5' >target/five-$i
cat target/block??.stat >target/hist-$i
echo hit "$i";awk '$3>=6' target/five-$i
done
cat target/five-? | LC_ALL=C sort >target/shortlist.txt
cmp shortlist.txt target/shortlist.txt
