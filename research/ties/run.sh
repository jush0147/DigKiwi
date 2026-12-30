#!/usr/bin/env bash
# run.sh SHORTFALL_RESULTS     Everything in results.txt: about a minute on 4 threads. SHORTFALL_RESULTS is research/shortfall/results of 79bcca31e424b137459ce8e5e347bb5354e55ff8 (#375).
set -euo pipefail; theirs=$(cd "$1" && pwd); cd "$(dirname "$0")"; d=$(mktemp -d); g++ -O3 -march=native -std=c++17 -pthread ties.cpp -o "$d/ties"; python3 -I compare.py "$theirs" "$d/pre.txt"
t() { "$d/ties" "$@" 2>> "$d/log"; }
t all 6 1; t all 10 2; t random 9 3 60000 11; t random 7 4 6000 12; t random 7 5 1000 13; "$d/ties" file 6 "$d/pre.txt" 2> "$d/file.out" | sed 's/file :/boards of #375:/'; python3 -I compare.py "$theirs" "$d/pre.txt" "$d/file.out"
