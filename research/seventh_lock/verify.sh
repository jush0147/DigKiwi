#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
mkdir -p target
tmp=$(mktemp -d target/check.XXXXXXXX)
echo "Artifacts in $tmp/data"
mkdir "$tmp/data"
python3 ../three_digs/shapes.py "$tmp/shapes"
python3 inputs.py >"$tmp/hard"
g++ -O3 -std=c++17 -Wall -Wextra search.cpp -o "$tmp/run"
cargo build --locked --release --bin verify
bin="$(cargo metadata --format-version=1 --no-deps --locked | python3 -c 'import sys,json;print(json.load(sys.stdin)["target_directory"])')/release/verify"
for i in 0 1 2 3; do
    awk -v i="$i" '{k=($1==10?0:$1==989?1:$1<500?2:3); if(k==i)print}' "$tmp/hard" >"$tmp/h$i"
done
for pair in '0 1' '2 3'; do
    pids=()
    for i in $pair; do
        for m in upper low; do
            "$tmp/run" "$tmp/shapes" "$m" <"$tmp/h$i" >"$tmp/$m$i" 2>"$tmp/$m$i.log" &
            pids+=("$!")
        done
    done
    for pid in "${pids[@]}"; do wait "$pid"; done
    echo "Completed parts $pair"
done
printf '010 IJSOZTL\n010 IJLZTOS\n'|"$tmp/run" "$tmp/shapes" detail >"$tmp/data/cuts.txt"
python3 summarize.py "$tmp"
"$bin" <"$tmp/data/routes.txt" | tee "$tmp/data/replay.txt"
if [[ -d data ]]; then
    for f in routes.txt summary.json replay.txt cuts.txt; do cmp "data/$f" "$tmp/data/$f"; done
    echo 'All outputs match.'
fi
