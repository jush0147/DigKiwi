#!/usr/bin/env bash
# From research/slice_bounds. No writes to the tracked evidence.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
out="$(mktemp -d target/check.XXXXXXXX)"
export SOLVER="$out/solver"
"${CXX:-g++}" -std=c++17 -O3 -Wall -Wextra -pedantic solver.cpp -o "$SOLVER"
python3 reach.py "$out/routes.txt"
python3 aba.py "$out"
cargo run --quiet --release --locked -- aba < "$out/aba_moves.txt"
cargo run --quiet --release --locked < data/opus.csv > "$out/streams.txt"
seq 0 63 | cargo run --quiet --release --locked > "$out/extra.txt"
python3 experiment.py "$out"
python3 summarize.py "$out"
python3 check.py "$out"
python3 cross.py "$out"
for file in data/*; do
    case "$file" in
        data/opus.csv|data/junction.json) continue ;;
    esac
    cmp "$file" "$out/${file#data/}"
done
echo "All generated evidence matched in $out"
