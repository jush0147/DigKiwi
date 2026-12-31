#!/bin/bash
# Every case of search.sh, skipping those already in results/search.csv; the exact values are deleted when large
cd "$(dirname "$0")"; T=${TMP_DIR:-/tmp/claude-0/s/233173974209/scratchpad/nv}
while read -r W H K M n f; do
  o=free; [ -n "$f" ] && o=bag
  grep -q "^$o,$W,$H,$K,$M," results/search.csv 2>/dev/null && continue
  ./search.sh $W $H $K $M $n $f > $T/now.csv && cat $T/now.csv >> results/search.csv
  find $T -name "$W$H$K$M$o.v" -size +300M -delete
done <<'L'
4 3 1 1 4000000
4 3 2 1 4000000
4 3 3 1 2000000
4 3 4 1 1000000
4 3 5 1 500000
4 3 2 2 4000000
4 3 3 2 2000000
4 3 4 2 1000000
4 3 3 3 1000000
4 3 4 3 500000
4 4 1 1 4000000
4 4 2 1 2000000
4 4 3 1 1000000
4 4 4 1 500000
4 4 2 2 2000000
4 4 3 2 1000000
4 4 3 3 500000
5 3 1 1 2000000
5 3 2 1 1000000
5 3 3 1 500000
5 3 4 1 200000
5 3 2 2 1000000
5 3 3 2 300000
5 4 1 1 1000000
5 4 2 1 500000
5 4 2 2 300000
6 3 1 1 1000000
6 3 2 1 500000
6 3 3 1 200000
6 3 2 2 300000
4 3 2 1 2000000 -DBAG
4 3 3 1 1000000 -DBAG
4 3 3 2 1000000 -DBAG
4 3 4 1 500000 -DBAG
5 3 2 1 500000 -DBAG
L
# Everything known in advance
while read -r W H T N o; do
  grep -q "^$W,$H,${o:-free}," results/oracle.csv 2>/dev/null && continue
  g++ -O3 -march=native -std=c++20 -fopenmp -DW=$W -DH=$H oracle.cpp -o /tmp/oracle$W$H && /tmp/oracle$W$H shapes.txt $T $N $o >> results/oracle.csv 2>> results/oracle.log
done <<'L'
4 3 1000 32
4 3 1000 32 bag
4 4 1000 32
4 4 1000 32 bag
4 5 600 8 bag
4 5 600 8
5 3 1000 16 bag
5 3 1000 16
5 4 600 8 bag
5 4 600 8
6 3 600 8 bag
6 3 600 8
7 3 400 6 bag
7 3 400 6
6 4 300 4 bag
8 3 300 4 bag
L
