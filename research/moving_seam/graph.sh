#!/usr/bin/env bash
set -euo pipefail
name=${1:-input}
split -n l/4 -d "target/$name" "target/$name.part"
pids=()
for part in 00 01 02 03; do
    target/release/moving-seam <"target/$name.part$part" >"target/$name.graph$part" &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
cat target/"$name".graph{00,01,02,03} >"target/$name.graph"
