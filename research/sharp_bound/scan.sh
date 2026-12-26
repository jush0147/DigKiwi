#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
if [[ ! -x target/release/second-hole ]]; then bash build.sh; fi
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
g++ -O3 -std=c++20 -march=native screen.cpp -o target/scan5
g++ -O3 -std=c++20 -march=native four.cpp -o target/scan4
for g in 4 5; do
    f=target/grid$g
    python3 search.py "$g" jobs >"$f"
    split -n l/4 -d "$f" "$f.in"
    printf '%s\n' "$f".in?? | xargs -P4 -I{} bash -c 'target/scan"$1" <"$2" >"$2.out"' _ "$g" {}
    cat "$f".in??.out >"$f.out"
    cmp "$f.out" <(xz -dc "grid$g.xz")
    python3 search.py "$g" evaluate >"$f.txt"
    cmp "$f.txt" "grid$g.txt"
done
echo 'Both discovery grids reproduced.'
