#!/usr/bin/env bash
# several.sh     Everything in several.txt, about three minutes on 4 threads. boards.txt.gz: real boards of V2 Wide 48 Net from the lessons of #376 (branch research/opus/batch, lessons-0 of siblings-0 .. 27), drawn by boards.py and shuffled.
set -euo pipefail; cd "$(dirname "$0")"; d=$(mktemp -d); g++ -O3 -march=native -std=c++20 -pthread several.cpp -o "$d/several"; zcat boards.txt.gz > "$d/b"
t() { "$d/several" "$1" "$2" "$d/b" "$3" "$4" "$5"; }
echo "== the truth found with the area bound only"; t 1 6 20000 400000 0; t 2 5 12000 400000 0; t 3 4 3000 400000 0; t 4 3 600 400000 0
echo "== with the last bound, more holes"; t 4 8 6000 100000 2; t 5 8 4000 100000 2; t 6 8 600 100000 2; t 7 8 300 100000 2; t 8 8 300 100000 2
