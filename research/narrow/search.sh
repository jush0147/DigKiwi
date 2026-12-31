#!/bin/bash
# search.sh W H K M STEPS [flags]: order,W,H,K,M,judge knows Hold,holes known to the judge,loss,se,best pieces a hole,pieces a hole,loss %
cd "$(dirname "$0")"; T=${TMP_DIR:-/tmp/claude-0/s/233173974209/scratchpad/nv}; f=free; [[ " $* " == *" -DBAG "* ]] && f=bag; t=$T/$1$2$3$4$f; mkdir -p $T
o="-O3 -march=native -ffast-math -std=c++20 -fopenmp -w -DW=$1 -DH=$2 -DK=$3 -DM=$4 ${*:6}"
[ -f $t.v ] || { g++ $o solve.cpp -o $t.solve && $t.solve shapes.txt 400 $t.v >/dev/null 2>&1; }
g++ $o search.cpp -o $t.search && $t.search shapes.txt $t.v $5 1
