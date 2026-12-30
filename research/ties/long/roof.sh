#!/usr/bin/env bash
# roof.sh GAMES OUT     Does the limit of six rows above the garbage cost anything on boards the player really reaches? GAMES: the 64 games of #352 (research/visible_cost/blind at f898e2bc). About a minute on 4 threads.
set -euo pipefail; g=$(cd "$1" && pwd); o=$(mkdir -p "$2" && cd "$2" && pwd); cd "$(dirname "$0")"; export EACH=1
g++ -O3 -march=native -std=c++20 -pthread ../order.cpp -o "$o/six"; g++ -O3 -march=native -std=c++20 -pthread roof.cpp -o "$o/eleven"; python3 ../take.py "$g" "$o/all" 1 >&2; awk '{if(split($1,a,"/")>=5)print}' "$o/all" > "$o/high"
for x in "high 1" "high 2" "high 3" "high 4" "high 5" "high 6" "all 4"; do set -- $x; "$o/six" real 30 "$o/$1" 99999 400000 $2 ../legal.txt 2> "$o/a" > /dev/null; "$o/eleven" tall 30 "$o/$1" 99999 400000 $2 ../legal.txt shapes.txt 2> "$o/b" > /dev/null; echo -n "$1 boards, "; python3 roof.py "$o/$1" "$o/a" "$o/b"; done
