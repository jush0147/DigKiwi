#!/usr/bin/env bash
# order.sh OUT [short]     Everything in ORDER.md into the new folder OUT, about 45 minutes on 4 threads, most of it the hurry runs; short: the first 300 boards of those.
# The movement tables legal.txt and the 200,000 samples come from the engine: git apply research/ties/print.patch, then LANDING_OUT=DIR cargo test --release -p blockfish --features flux --lib print_landing_tables -- --ignored
set -euo pipefail; o=$(mkdir -p "$1" && cd "$1" && pwd); n=2055; [ "${2:-}" = short ] && n=300; cd "$(dirname "$0")"; g++ -O3 -march=native -std=c++20 -pthread order.cpp -o "$o/order"; zcat order_boards.txt.gz > "$o/b"
for d in 1 2 3; do "$o/order" check 9 "$o/b" 600 100000 $d legal.txt; done
"$o/order" plain 8 "$o/b" 2055 3000000 1 legal.txt; "$o/order" plain 8 "$o/b" 300 2000000 2 legal.txt; "$o/order" plain 8 "$o/b" 60 3000000 3 legal.txt
for d in 1 2 3 4 5 6; do EACH=1 "$o/order" real 30 "$o/b" 2055 1000000 $d legal.txt 2> "$o/r.$d"; done; python3 parts.py "$o"/r.?
for d in 1 2 3; do "$o/order" rush 14 "$o/b" $n 100000 $d legal.txt > "$o/w.$d"; awk 'NR==FNR{if($2<0||$3<0||$4<0||$6<0)x[FNR]=1;next} FNR in x' "$o/w.$d" "$o/b" > "$o/left"; "$o/order" rush 15 "$o/left" 9999 400000 $d legal.txt > "$o/again.$d"; awk 'FILENAME!=ARGV[2]{a[FNR]=$0;next} ($2<0||$3<0||$4<0||$6<0){$0=a[++k]} 1' "$o/again.$d" "$o/w.$d" > "$o/v.$d"; done; python3 rush.py "$o"/v.?
