#!/bin/bash
# run.sh W H K M [flags]: compiles and solves one case, skips it when solve.csv has it
cd "$(dirname "$0")"; f=free; [[ " $* " == *" -DBAG "* ]] && f=bag
grep -q "^$f,$1,$2,$3,$4," results/solve.csv 2>/dev/null && exit
x=$(mktemp); g++ -O3 -march=native -ffast-math -std=c++20 -fopenmp -DW=$1 -DH=$2 -DK=$3 -DM=$4 "${@:5}" solve.cpp -o $x && $x shapes.txt 400 2>>results/solve.log >> results/solve.csv; rm $x
