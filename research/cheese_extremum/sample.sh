#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target "$1"
g++ -O3 -std=c++17 -Wall -Wextra -pedantic sample.cpp -o target/sample
for mode in "${@:2}"; do
    pids=()
    for start in 100 132 164 196; do
        target/sample "$start" 32 131072 "$mode" > "target/shard-$start.csv" &
        pids+=("$!")
    done
    for p in "${pids[@]}"; do wait "$p"; done
    cat target/shard-{100,132,164,196}.csv > "$1/$mode.csv"
done
