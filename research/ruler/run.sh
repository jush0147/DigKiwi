#!/usr/bin/env bash
# run.sh OUT GAMES PROGRAM     GAMES: the folder research/visible_cost/blind of commit f898e2bc. PROGRAM: digkiwi-decide built from main bdc25a21 with --features convert-study. About 20 minutes on 4 threads.
set -euo pipefail; o=$(mkdir -p "$1" && cd "$1" && pwd); g=$(cd "$2" && pwd); p=$(realpath "$3"); cd "$(dirname "$0")"; L=../ties/legal.txt; python3 replay.py . $L "$g"
P() { n=$1; shift; python3 play.py $L "$g" 5 "$p" "$o" "$n" "$@"; }
P flux --strategy flux; P kite --strategy kite; P tilt --strategy tilt; P wide --strategy wide; P v2 --strategy wide_v2; P convert --strategy convert; P four --strategy wide_v2 --samples 4; P net --strategy wide_v2 --samples 4 --leaf
g++ -O3 -march=native -std=c++20 -pthread finish.cpp -o "$o/finish"; "$o/finish" 200000 $L "$o"/{flux,kite,tilt,wide,v2,convert,four,net}
python3 compare.py "$o" wide-v2=+0.73 v2-four=+0.65 four-net=+1.09 convert-v2=+0.01 flux-wide=+6 kite-wide=+1.5 tilt-wide=+1.7 wide-net=+2.47
